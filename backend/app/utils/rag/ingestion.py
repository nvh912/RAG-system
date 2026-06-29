import os
import json
import pickle
import re
from typing import List

from langchain_core.documents import Document
from langchain_groq import ChatGroq
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_qdrant import QdrantVectorStore
from langchain_core.messages import HumanMessage
from rank_bm25 import BM25Okapi

from backend.app.utils.qdrant.qdrant_client import get_qdrant_client, COLLECTION_NAME, ensure_collection_exists, QDRANT_URL
from backend.app.utils.minio.minio_client import download_to_tempfile
from backend.app.database.connection import SessionLocal
from backend.app.models.document import Document as DBDocument

# --- Configuration for Multimodal RAG ---
EMBEDDING_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
GROQ_MODEL_NAME = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")
IMAGE_MIME_TYPE = "image/png"
PDF_OCR_LANGUAGES = ["eng", "vie"]
BM25_INDEX_PATH = "/app/backend/data/bm25_index.pkl"
MAX_IMAGE_KB = 300

_embedding_model = None
def get_embedding_model():
    global _embedding_model
    if _embedding_model is None:
        _embedding_model = HuggingFaceEmbeddings(
            model_name=EMBEDDING_MODEL_NAME,
            model_kwargs={"device": "cpu", "local_files_only": False},
            encode_kwargs={"normalize_embeddings": True},
        )
    return _embedding_model

# --- Unstructured Parsing ---
def partition_document(file_path: str):
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".pdf":
        from unstructured.partition.pdf import partition_pdf
        try:
            elements = partition_pdf(
                filename=file_path,
                strategy="hi_res",
                languages=PDF_OCR_LANGUAGES,
                extract_images_in_pdf=True,
                extract_image_block_types=["Image", "Table"],
                extract_image_block_to_payload=True,
                infer_table_structure=True,
            )
        except Exception as e:
            print(f"Warning: hi_res strategy failed ({e}), falling back to fast strategy")
            elements = partition_pdf(
                filename=file_path,
                strategy="fast",
                languages=PDF_OCR_LANGUAGES,
                infer_table_structure=True,
            )
    else:
        raise ValueError(f"Unsupported file type: {ext}")
    return elements

def create_chunks_by_title(elements) -> list:
    from unstructured.chunking.title import chunk_by_title
    return chunk_by_title(
        elements,
        max_characters=2000,
        combine_text_under_n_chars=500,
        new_after_n_chars=1500,
    )

def extract_source_info(chunk, pdf_name: str) -> dict:
    pages = set()
    title = ""
    orig_elements = getattr(chunk.metadata, "orig_elements", None) if hasattr(chunk, "metadata") else None
    if orig_elements:
        for elem in orig_elements:
            page_num = getattr(getattr(elem, "metadata", None), "page_number", None)
            if page_num: pages.add(page_num)
    else:
        page_num = getattr(getattr(chunk, "metadata", None), "page_number", None)
        if page_num: pages.add(page_num)
        
    sorted_pages = sorted(pages)
    page_range = f"Page {sorted_pages[0]}" if len(sorted_pages) == 1 else (f"Pages {sorted_pages[0]}-{sorted_pages[-1]}" if sorted_pages else "Page unknown")
    
    return {
        "filename": pdf_name,
        "pages": sorted_pages,
        "page_range": page_range,
        "title": getattr(chunk.metadata, "title", "") if hasattr(chunk, "metadata") else "",
    }

def separate_content_types(chunk) -> dict:
    text_parts, tables, images, types_found = [], [], [], []
    orig_elements = getattr(chunk.metadata, "orig_elements", None) if hasattr(chunk, "metadata") else None
    
    if orig_elements:
        for elem in orig_elements:
            t = type(elem).__name__
            types_found.append(t)
            if t == "Table":
                tables.append(getattr(elem.metadata, "text_as_html", None) or str(elem))
                text_parts.append(f"[TABLE {len(tables)}]\n{str(elem)}")
            elif t == "Image":
                img = getattr(elem.metadata, "image_base64", None)
                if img: images.append(img)
                text_parts.append(f"[IMAGE {len(images)} extracted as base64]")
            else:
                text_parts.append(str(elem))
    else:
        text_parts.append(str(chunk))
        types_found.append(type(chunk).__name__)
        
    return {"text": "\n".join(text_parts), "tables": tables, "images": images, "types": list(set(types_found))}

def compress_image_b64(image_b64: str, max_kb: int = MAX_IMAGE_KB) -> str | None:
    import base64, io
    try:
        from PIL import Image
        raw = image_b64.split(",", 1)[-1] if "," in image_b64 else image_b64
        img_bytes = base64.b64decode(raw)
        if len(img_bytes) <= max_kb * 1024: return raw
        img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
        if max(img.size) > 1024:
            img.thumbnail((1024, 1024), Image.LANCZOS)
        for quality in (85, 70, 55, 40):
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=quality, optimize=True)
            if len(buf.getvalue()) <= max_kb * 1024:
                return base64.b64encode(buf.getvalue()).decode("utf-8")
    except Exception:
        pass
    return None

def create_ai_summary(text: str, tables: List[str], images: List[str], llm) -> str:
    prompt = """Create an ENHANCED SEARCHABLE DESCRIPTION for retrieval purposes.
PRIORITY: Findability over brevity. Be thorough and detailed, NOT concise.
MANDATORY tasks:
1. DESCRIPTION: Write a rich, detailed description of the content. Preserve all important terms, names, headings, captions, formulas, and numeric values verbatim.
2. KEY DATA POINTS: Extract and list ALL key facts, numbers, statistics, dates, percentages, and data points explicitly.
3. TABLE ANALYSIS (if tables present): Describe each table's headers and list important cell values so questions about any cell can be retrieved.
4. IMAGE/CHART ANALYSIS (if images present): Describe visual patterns, trends, axes labels, legends, and key data shown in charts or diagrams.
5. PREDICTED QUESTIONS: Generate 5-8 questions a user might ask that would be answered by this content. Think like the end user.
6. ALTERNATIVE SEARCH TERMS: List 10+ alternative terms, synonyms, abbreviations, and related concepts that someone might use to search for this content."""
    
    if text.strip(): prompt += f"\nTEXT:\n{text}\n"
    if tables:
        prompt += "\nTABLES (HTML):\n"
        for i, tbl in enumerate(tables, 1): prompt += f"Table {i}:\n{tbl}\n"
    if images: prompt += f"\nIMAGES: {len(images)} image(s) extracted.\n"
    
    content = [{"type": "text", "text": prompt}]
    for image_b64 in images:
        compressed = compress_image_b64(image_b64)
        if compressed:
            content.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{compressed}"}})
            
    try:
        return llm.invoke([HumanMessage(content=content)]).content
    except Exception as e:
        print(f"Vision call failed ({e}), falling back to text-only.")
        return llm.invoke([HumanMessage(content=prompt)]).content

def summarise_chunks(chunks, pdf_name: str, user_id: int, document_id: int) -> List[Document]:
    llm = ChatGroq(model=GROQ_MODEL_NAME, temperature=0)
    docs = []
    
    for i, chunk in enumerate(chunks):
        data = separate_content_types(chunk)
        source = extract_source_info(chunk, pdf_name)
        
        if data["tables"] or data["images"]:
            try:
                content = create_ai_summary(data["text"], data["tables"], data["images"], llm)
            except Exception as e:
                content = data["text"]
        else:
            content = data["text"]
            
        if not content.strip(): continue
        
        doc = Document(
            page_content=content,
            metadata={
                "original_content": json.dumps({"raw_text": data["text"], "tables_html": data["tables"], "images_base64": []}, ensure_ascii=False), # Exclude base64 from Qdrant metadata to save space
                "source": pdf_name, # used by generation.py
                "page": source["pages"][0] - 1 if source["pages"] else 0, # used by generation.py
                "source_page_range": source["page_range"],
                "source_title": source["title"],
                "content_types": json.dumps(data["types"], ensure_ascii=False),
                "user_id": user_id,
                "document_id": document_id
            }
        )
        docs.append(doc)
    return docs

# --- BM25 Processing ---
def tokenize_text(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower(), flags=re.UNICODE)

def document_search_text(doc: Document) -> str:
    parts = [
        doc.page_content,
        doc.metadata.get("source", ""),
        doc.metadata.get("source_title", ""),
        doc.metadata.get("source_page_range", ""),
    ]
    try:
        original = json.loads(doc.metadata.get("original_content", "{}"))
        parts.append(original.get("raw_text", ""))
        parts.extend(original.get("tables_html", []) or [])
    except Exception:
        pass
    return "\n".join(str(part) for part in parts if part)

def sync_bm25_index(new_docs: List[Document]):
    """Merge new documents into global BM25 index."""
    os.makedirs(os.path.dirname(BM25_INDEX_PATH), exist_ok=True)
    all_docs = []
    
    if os.path.exists(BM25_INDEX_PATH):
        try:
            with open(BM25_INDEX_PATH, "rb") as f:
                data = pickle.load(f)
            all_docs = data.get("documents", [])
        except Exception as e:
            print(f"Error loading BM25 index: {e}")
            
    all_docs.extend(new_docs)
    
    # Rebuild index
    corpus = [tokenize_text(document_search_text(doc)) for doc in all_docs]
    bm25 = BM25Okapi(corpus)
    
    with open(BM25_INDEX_PATH, "wb") as f:
        pickle.dump({"bm25": bm25, "documents": all_docs}, f)

# --- Background Task ---
def process_document_background(document_id: int, minio_key: str, user_id: int):
    db = SessionLocal()
    temp_file_path = None
    try:
        doc = db.query(DBDocument).filter(DBDocument.id == document_id).first()
        if not doc: return
        doc.status = "ingesting"
        db.commit()

        temp_file_path = download_to_tempfile(minio_key)
        if not temp_file_path: raise Exception("Failed to download file from MinIO")

        # 1. Parse and chunk
        elements = partition_document(temp_file_path)
        chunks = create_chunks_by_title(elements)
        
        # 2. AI Summarize and add metadata
        pdf_name = minio_key.split("/")[-1]
        documents = summarise_chunks(chunks, pdf_name, user_id, document_id)
        
        if not documents: raise ValueError("No valid chunks created")

        # 3. Store in Qdrant
        ensure_collection_exists()
        QdrantVectorStore.from_documents(
            documents,
            get_embedding_model(),
            url=QDRANT_URL,
            collection_name=COLLECTION_NAME,
        )

        # 4. Sync BM25
        sync_bm25_index(documents)

        doc.status = "ready"
        db.commit()
    except Exception as e:
        print(f"Error during document ingestion: {e}")
        db.rollback()
        doc = db.query(DBDocument).filter(DBDocument.id == document_id).first()
        if doc:
            doc.status = "error"
            db.commit()
    finally:
        if temp_file_path and os.path.exists(temp_file_path):
            os.remove(temp_file_path)
        db.close()
