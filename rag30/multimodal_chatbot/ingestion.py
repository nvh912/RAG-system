"""
ingestion.py – Multimodal PDF ingestion pipeline
- Parse PDF có ảnh/bảng bằng unstructured
- AI summarize chunk bằng Groq llama-3.3-70b-versatile
- Embedding bằng HuggingFaceEmbeddings (all-MiniLM-L6-v2)
- Luu metadata nguon: ten file, so trang, vi tri trong chunk
"""

import argparse
import json
import os
import pickle
import re
import shutil
import sys
from typing import List

from langchain_core.documents import Document
from langchain_groq import ChatGroq
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_chroma import Chroma
from langchain_core.messages import HumanMessage

from rank_bm25 import BM25Okapi
from dotenv import load_dotenv

load_dotenv(encoding="utf-8-sig")

for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace")

# ==================== Tesseract OCR Path ====================
TESSERACT_CANDIDATES = [
    os.getenv("TESSERACT_CMD", ""),
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
]


def configure_tesseract() -> str | None:
    for candidate in TESSERACT_CANDIDATES:
        if candidate and os.path.exists(candidate):
            tess_dir = os.path.dirname(candidate)
            os.environ["TESSERACT_CMD"] = candidate
            os.environ["PATH"] = tess_dir + os.pathsep + os.environ.get("PATH", "")

            tessdata_dir = os.path.join(tess_dir, "tessdata")
            if os.path.isdir(tessdata_dir):
                os.environ.setdefault("TESSDATA_PREFIX", tessdata_dir)

            try:
                import pytesseract
                pytesseract.pytesseract.tesseract_cmd = candidate
            except ImportError:
                pass

            return candidate

    return None


configure_tesseract()

EMBEDDING_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
GROQ_MODEL_NAME      = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
IMAGE_MIME_TYPE      = os.getenv("IMAGE_MIME_TYPE", "image/png")
PDF_OCR_LANGUAGES    = [
    lang.strip()
    for lang in os.getenv("PDF_OCR_LANGUAGES", "eng").replace("+", ",").split(",")
    if lang.strip()
]


# =============================================================
# Embedding model (singleton)
# =============================================================
_embedding_model = None

def get_embedding_model():
    global _embedding_model
    if _embedding_model is None:
        print(f"Loading HuggingFace embedding: {EMBEDDING_MODEL_NAME}")
        _embedding_model = HuggingFaceEmbeddings(
            model_name=EMBEDDING_MODEL_NAME,
            model_kwargs={"device": "cpu", "local_files_only": True},
            encode_kwargs={"normalize_embeddings": True},
        )
        print("Embedding model loaded.")
    return _embedding_model


# =============================================================
# Step 1: Parse PDF
# =============================================================

def partition_document(file_path: str):
    """Phân tích PDF/DOC/DOCX: text, bảng HTML, ảnh base64"""
    ext = os.path.splitext(file_path)[1].lower()
    print(f"Parsing: {file_path}")

    if ext == ".pdf":
        tesseract_path = configure_tesseract()
        if tesseract_path:
            print(f"  Tesseract OCR: {tesseract_path}")
        else:
            print("  Warning: Tesseract OCR not found. hi_res OCR may fail.")

        from unstructured.partition.pdf import partition_pdf

        try:
            elements = partition_pdf(
                filename=file_path,
                strategy="hi_res",
                languages=PDF_OCR_LANGUAGES,
                extract_images_in_pdf=True,
                extract_image_block_types=["Image", "Table"],
                extract_image_block_output_dir=None,
                extract_image_block_to_payload=True,
                infer_table_structure=True,
            )
        except Exception as e:
            print(f"  Warning: hi_res strategy failed ({type(e).__name__}), falling back to fast strategy")
            elements = partition_pdf(
                filename=file_path,
                strategy="fast",
                languages=PDF_OCR_LANGUAGES,
                infer_table_structure=True,
            )
    elif ext == ".docx":
        from unstructured.partition.docx import partition_docx

        elements = partition_docx(
            filename=file_path,
            infer_table_structure=True,
            include_page_breaks=True,
        )
    elif ext in {".doc", ".docs"}:
        from unstructured.partition.doc import partition_doc

        elements = partition_doc(filename=file_path)
    else:
        raise ValueError(
            f"Unsupported file type: {ext}. Supported extensions: .pdf, .doc, .docx, .txt, .text"
        )

    print(f"Parsed {len(elements)} elements")
    return elements


def create_chunks_by_title(elements) -> list:
    from unstructured.chunking.title import chunk_by_title

    chunks = chunk_by_title(
        elements,
        max_characters=2000,
        combine_text_under_n_chars=500,
        new_after_n_chars=1500,
    )
    print(f"Created {len(chunks)} chunks")
    return chunks


def read_text_file(file_path: str) -> str:
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


def split_text_into_chunks(text: str, max_characters: int = 2000) -> list[str]:
    text = text.strip()
    if not text:
        return []

    chunks = []
    start = 0
    while start < len(text):
        end = min(start + max_characters, len(text))
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        start = end
    return chunks


def create_text_documents(text: str, source_path: str) -> List[Document]:
    chunks = split_text_into_chunks(text)
    filename = os.path.basename(source_path)
    docs = []

    for chunk in chunks:
        docs.append(Document(
            page_content=chunk,
            metadata={
                "original_content": json.dumps({
                    "raw_text": chunk,
                    "tables_html": [],
                    "images_base64": [],
                }, ensure_ascii=False),
                "source_filename": filename,
                "source_pages": json.dumps([1]),
                "source_page_range": "Page 1",
                "source_title": "",
                "source_pdf_path": source_path,
            },
        ))

    print(f"Created {len(docs)} text documents")
    return docs


# =============================================================
# Step 2: Extract source info from chunk elements
# =============================================================

def extract_source_info(chunk, pdf_path: str) -> dict:
    """
    Trich xuat thong tin nguon tu chunk:
    - filename  : ten file PDF
    - pages     : danh sach cac so trang trong chunk
    - page_range: "trang X" hoac "trang X-Y"
    - title     : tieu de cua chunk (neu co)
    """
    filename  = os.path.basename(pdf_path)
    pages     = set()
    title     = ""

    orig_elements = None
    if hasattr(chunk, "metadata"):
        orig_elements = getattr(chunk.metadata, "orig_elements", None)
        title = getattr(chunk.metadata, "title", "") or ""

    if orig_elements:
        for elem in orig_elements:
            page_num = getattr(getattr(elem, "metadata", None), "page_number", None)
            if page_num:
                pages.add(page_num)
    else:
        page_num = getattr(getattr(chunk, "metadata", None), "page_number", None)
        if page_num:
            pages.add(page_num)

    sorted_pages = sorted(pages)
    if sorted_pages:
        if len(sorted_pages) == 1:
            page_range = f"Page {sorted_pages[0]}"
        else:
            page_range = f"Pages {sorted_pages[0]}-{sorted_pages[-1]}"
    else:
        page_range = "Page unknown"

    return {
        "filename":   filename,
        "pages":      sorted_pages,
        "page_range": page_range,
        "title":      title,
    }


def separate_content_types(chunk) -> dict:
    """Phân loại nội dung: text, bảng, ảnh"""
    text_parts, tables, images, types_found = [], [], [], []

    orig_elements = None
    if hasattr(chunk, "metadata") and hasattr(chunk.metadata, "orig_elements"):
        orig_elements = chunk.metadata.orig_elements

    if orig_elements:
        for elem in orig_elements:
            t = type(elem).__name__
            types_found.append(t)
            if t == "Table":
                table_html = getattr(elem.metadata, "text_as_html", None) or str(elem)
                tables.append(table_html)
                text_parts.append(f"[TABLE {len(tables)}]\n{str(elem)}")
            elif t == "Image":
                img = getattr(elem.metadata, "image_base64", None)
                if img:
                    images.append(img)
                text_parts.append(f"[IMAGE {len(images)} extracted as base64]")
            else:
                text_parts.append(str(elem))
    else:
        text_parts.append(str(chunk))
        types_found.append(type(chunk).__name__)

    return {
        "text":   "\n".join(text_parts),
        "tables": tables,
        "images": images,
        "types":  list(set(types_found)),
    }


def image_data_url(image_b64: str, mime_type: str = IMAGE_MIME_TYPE) -> str:
    if image_b64.startswith("data:"):
        return image_b64
    return f"data:{mime_type};base64,{image_b64}"


def llm_supports_image_input(model_name: str) -> bool:
    mode = os.getenv("ENABLE_IMAGE_INPUT", "auto").strip().lower()
    if mode in {"1", "true", "yes", "on"}:
        return True
    if mode in {"0", "false", "no", "off"}:
        return False

    model = model_name.lower()
    vision_markers = ("vision", "multimodal", "image", "llava", "llama-4", "scout", "maverick")
    return any(marker in model for marker in vision_markers)


# Giới hạn kích thước ảnh gửi cho LLM (KB). Ảnh lớn hơn sẽ bị nén xuống.
MAX_IMAGE_KB = int(os.getenv("MAX_IMAGE_KB", "300"))


def compress_image_b64(image_b64: str, max_kb: int = MAX_IMAGE_KB) -> str | None:
    """
    Nén ảnh base64 xuống dưới max_kb trước khi gửi cho LLM.
    Trả về base64 JPEG đã nén, hoặc None nếu không thể xử lý.
    """
    import base64
    import io

    try:
        from PIL import Image
    except ImportError:
        # Pillow chưa cài → trả về ảnh gốc (không nén)
        raw = image_b64.split(",", 1)[-1] if "," in image_b64 else image_b64
        if len(raw) * 3 // 4 > max_kb * 1024:
            print(f"    WARN: Image too large ({len(raw)*3//4//1024}KB) and Pillow not installed. Skipping.")
            return None
        return raw

    try:
        # Decode base64 → bytes
        raw = image_b64.split(",", 1)[-1] if "," in image_b64 else image_b64
        img_bytes = base64.b64decode(raw)

        # Nếu ảnh đã đủ nhỏ, trả về luôn
        if len(img_bytes) <= max_kb * 1024:
            return raw

        print(f"    Compressing image {len(img_bytes)//1024}KB → target <{max_kb}KB...")

        img = Image.open(io.BytesIO(img_bytes)).convert("RGB")

        # Giảm kích thước nếu ảnh quá lớn (giữ tỷ lệ)
        max_dim = 1024
        if max(img.size) > max_dim:
            img.thumbnail((max_dim, max_dim), Image.LANCZOS)

        # Thử nén JPEG với quality giảm dần
        for quality in (85, 70, 55, 40):
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=quality, optimize=True)
            compressed_bytes = buf.getvalue()
            if len(compressed_bytes) <= max_kb * 1024:
                result = base64.b64encode(compressed_bytes).decode("utf-8")
                print(f"    Compressed to {len(compressed_bytes)//1024}KB (quality={quality})")
                return result

        # Nếu vẫn còn quá lớn, skip ảnh này
        print(f"    WARN: Cannot compress image below {max_kb}KB. Skipping.")
        return None

    except Exception as e:
        print(f"    WARN: Image compression failed ({e}). Skipping.")
        return None


def create_ai_summary(text: str, tables: List[str], images: List[str], llm) -> str:
    """Groq summarize noi dung chunk voi enhanced prompt de tang kha nang retrieval"""
    prompt = """Create an ENHANCED SEARCHABLE DESCRIPTION for retrieval purposes.

PRIORITY: Findability over brevity. Be thorough and detailed, NOT concise.

MANDATORY tasks:
1. DESCRIPTION: Write a rich, detailed description of the content. Preserve all important terms, names, headings, captions, formulas, and numeric values verbatim.
2. KEY DATA POINTS: Extract and list ALL key facts, numbers, statistics, dates, percentages, and data points explicitly.
3. TABLE ANALYSIS (if tables present): Describe each table's headers and list important cell values so questions about any cell can be retrieved.
4. IMAGE/CHART ANALYSIS (if images present): Describe visual patterns, trends, axes labels, legends, and key data shown in charts or diagrams.
5. PREDICTED QUESTIONS: Generate 5-8 questions a user might ask that would be answered by this content. Think like the end user.
6. ALTERNATIVE SEARCH TERMS: List 10+ alternative terms, synonyms, abbreviations, and related concepts that someone might use to search for this content.

Output format (always follow this structure):
DESCRIPTION:
[detailed description of content]

KEY DATA POINTS:
[bullet list of all numbers, facts, statistics]

PREDICTED QUESTIONS:
- [question 1]
- [question 2]
- [question 3]
- [question 4]
- [question 5]

SEARCH TERMS:
[term1, term2, term3, ...]

"""
    if text.strip():
        prompt += f"TEXT:\n{text}\n\n"
    if tables:
        prompt += "TABLES (HTML):\n"
        for i, tbl in enumerate(tables, 1):
            prompt += f"Table {i}:\n{tbl}\n\n"
    if images:
        prompt += f"IMAGES: {len(images)} image(s) extracted as base64 and stored in metadata.\n"
    prompt += "\nNow generate the enhanced searchable description following the format above."

    if images and llm_supports_image_input(GROQ_MODEL_NAME):
        content = [{"type": "text", "text": prompt}]
        for image_b64 in images:
            compressed = compress_image_b64(image_b64)
            if compressed:
                content.append({
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{compressed}"},
                })
        try:
            return llm.invoke([HumanMessage(content=content)]).content
        except Exception as e:
            print(f"    WARN: Vision call failed ({e}), falling back to text-only summary.")
            return llm.invoke([HumanMessage(content=prompt)]).content

    return llm.invoke([HumanMessage(content=prompt)]).content


def summarise_chunks(chunks, llm, pdf_path: str) -> List[Document]:
    """Xu ly tat ca chunks: summarize + luu metadata nguon"""
    print(f"Summarizing {len(chunks)} chunks with Groq {GROQ_MODEL_NAME}...")
    docs  = []
    total = len(chunks)

    for i, chunk in enumerate(chunks):
        print(f"  [{i+1}/{total}] Processing...")
        data   = separate_content_types(chunk)
        source = extract_source_info(chunk, pdf_path)

        print(f"    Types: {data['types']} | Pages: {source['pages']} | Tables: {len(data['tables'])}, Images: {len(data['images'])}")

        if data["tables"] or data["images"]:
            print("    -> AI summarizing multimodal content...")
            try:
                content = create_ai_summary(data["text"], data["tables"], data["images"], llm)
                print("    OK")
            except Exception as e:
                print(f"    WARN: {e} - using raw text")
                content = data["text"]
        else:
            content = data["text"]

        if not content.strip():
            continue

        doc = Document(
            page_content=content,   # Summary dung de embedding/retrieval
            metadata={
                # Du lieu goc gui cho LLM khi generate
                "original_content": json.dumps({
                    "raw_text":      data["text"],
                    "tables_html":   data["tables"],
                    "images_base64": data["images"],
                }, ensure_ascii=False),
                # Metadata nguon de trich dan
                "source_filename":   source["filename"],
                "source_pages":      json.dumps(source["pages"]),
                "source_page_range": source["page_range"],
                "source_title":      source["title"],
                "source_pdf_path":   pdf_path,
                "content_types":     json.dumps(data["types"], ensure_ascii=False),
                "n_tables":          len(data["tables"]),
                "n_images":          len(data["images"]),
            }
        )
        docs.append(doc)

    print(f"Processed {len(docs)} chunks")
    return docs


# =============================================================
# Step 3: Vector store + BM25
# =============================================================

def create_vector_store(documents: List[Document],
                        persist_directory: str = "db/chroma_db",
                        reset: bool = True):
    print("Creating ChromaDB vector store...")
    if reset and os.path.isdir(persist_directory):
        print(f"Resetting existing ChromaDB at {persist_directory}")
        shutil.rmtree(persist_directory)

    vs = Chroma.from_documents(
        documents=documents,
        embedding=get_embedding_model(),
        persist_directory=persist_directory,
        collection_metadata={"hnsw:space": "cosine"},
    )
    print(f"Saved to {persist_directory}")
    return vs


def tokenize_text(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower(), flags=re.UNICODE)


def document_search_text(doc: Document) -> str:
    parts = [
        doc.page_content,
        doc.metadata.get("source_filename", ""),
        doc.metadata.get("source_title", ""),
        doc.metadata.get("source_page_range", ""),
    ]

    try:
        original = json.loads(doc.metadata.get("original_content", "{}"))
    except (json.JSONDecodeError, TypeError):
        original = {}

    parts.append(original.get("raw_text", ""))
    parts.extend(original.get("tables_html", []) or [])

    return "\n".join(str(part) for part in parts if part)


def create_bm25_index(documents: List[Document],
                      index_path: str = "multimodal_chatbot/bm25_index.pkl"):
    print("Creating BM25 index...")
    corpus = [tokenize_text(document_search_text(doc)) for doc in documents]
    bm25   = BM25Okapi(corpus)

    # Tạo thư mục nếu không tồn tại
    os.makedirs(os.path.dirname(index_path), exist_ok=True)

    with open(index_path, "wb") as f:
        pickle.dump({"bm25": bm25, "documents": documents}, f)
    print(f"BM25 saved to {index_path}")
    return bm25, documents


# =============================================================
# Pipeline
# =============================================================

def list_supported_files(folder_path: str) -> list[str]:
    supported_exts = {".pdf", ".doc", ".docs", ".docx", ".txt", ".text"}
    files = []
    for entry in os.listdir(folder_path):
        full_path = os.path.join(folder_path, entry)
        if os.path.isfile(full_path) and os.path.splitext(full_path)[1].lower() in supported_exts:
            files.append(full_path)
    return sorted(files)


def ingest_document(file_path: str, llm) -> List[Document]:
    ext = os.path.splitext(file_path)[1].lower()
    if ext in {".txt", ".text"}:
        print(f"Parsing text file: {file_path}")
        text = read_text_file(file_path)
        return create_text_documents(text, file_path)

    elements = partition_document(file_path)
    chunks = create_chunks_by_title(elements)
    return summarise_chunks(chunks, llm, file_path)


def run_ingestion_pipeline(
    source_path: str,
    persist_directory: str = "db/chroma_db",
    bm25_index_path:   str = "multimodal_chatbot/bm25_index.pkl",
    reset_vector_store: bool = True,
):
    print("Starting Multimodal RAG Ingestion Pipeline")
    print("=" * 60)

    llm = ChatGroq(
        model=GROQ_MODEL_NAME,
        temperature=0,
        api_key=os.getenv("GROQ_API_KEY"),
    )

    documents: List[Document] = []
    if os.path.isdir(source_path):
        print(f"Scanning folder: {source_path}")
        files = list_supported_files(source_path)
        if not files:
            raise ValueError(f"No supported files found in folder: {source_path}")

        for file_path in files:
            print(f"\nProcessing file: {file_path}")
            documents.extend(ingest_document(file_path, llm))
    else:
        documents = ingest_document(source_path, llm)

    if not documents:
        raise ValueError("No documents were created during ingestion.")

    vs = create_vector_store(documents, persist_directory, reset=reset_vector_store)

    # Fix: khi reset=False (thêm file mới), merge docs cũ + mới trước khi build BM25
    # để ChromaDB và BM25 luôn đồng bộ với nhau
    if not reset_vector_store and os.path.exists(bm25_index_path):
        print("Merging with existing BM25 index...")
        try:
            with open(bm25_index_path, "rb") as f:
                old_data = pickle.load(f)
            old_docs = old_data.get("documents", [])
            # Loại bỏ duplicate theo page_content
            existing_contents = {doc.page_content for doc in old_docs}
            new_only = [d for d in documents if d.page_content not in existing_contents]
            documents = old_docs + new_only
            print(f"  Old docs: {len(old_docs)} | New docs: {len(new_only)} | Total: {len(documents)}")
        except Exception as e:
            print(f"  WARNING: Could not load old BM25 index ({e}). Rebuilding from new docs only.")

    bm25, docs = create_bm25_index(documents, bm25_index_path)

    print(f"\nIngestion complete! Indexed {len(documents)} total chunks.")
    return vs, bm25, docs


def load_existing_index(
    persist_directory: str = "multimodal_chatbot/chroma_db",
    bm25_index_path:   str = "multimodal_chatbot/bm25_index.pkl",
):
    print("Loading existing indexes...")
    vs = Chroma(
        persist_directory=persist_directory,
        embedding_function=get_embedding_model(),
        collection_metadata={"hnsw:space": "cosine"},
    )
    with open(bm25_index_path, "rb") as f:
        data = pickle.load(f)
    data["bm25"] = BM25Okapi([tokenize_text(document_search_text(doc)) for doc in data["documents"]])
    print(f"Loaded {len(data['documents'])} documents")
    return vs, data["bm25"], data["documents"]


def main():
    parser = argparse.ArgumentParser(
        description="Ingest documents into Chroma and BM25 indexes from a file or docs folder."
    )
    parser.add_argument(
        "source_path",
        nargs="?",
        default="docs",
        help="Path to a document file or folder to ingest (default: docs)",
    )
    parser.add_argument(
        "--persist-dir",
        default="db/chroma_db",
        help="Directory where Chroma persistence files are stored",
    )
    parser.add_argument(
        "--bm25-path",
        default="multimodal_chatbot/bm25_index.pkl",
        help="Path to save the BM25 index pickle",
    )
    args = parser.parse_args()

    run_ingestion_pipeline(
        source_path=args.source_path,
        persist_directory=args.persist_dir,
        bm25_index_path=args.bm25_path,
    )


if __name__ == "__main__":
    main()
