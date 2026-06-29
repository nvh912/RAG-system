"""
chatbot.py – Multimodal RAG Chatbot CLI

Architecture:
  INDEXING   : embed AI-summary cua chunk
  GENERATION : lay raw_text + tables_html tu metadata -> gui cho LLM
  CITATION   : trich dan file, so trang cho moi chunk dung

LLM  : Groq llama-3.3-70b-versatile
Embed: HuggingFace all-MiniLM-L6-v2
Rerank: Cohere (khi > 10 chunks)
"""

import json
import os
import re
import sys
from typing import List

from langchain_core.documents import Document
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from dotenv import load_dotenv

try:
    from multimodal_chatbot.ingestion import run_ingestion_pipeline, load_existing_index
    from multimodal_chatbot.retrieval import multi_query_retrieval
    from multimodal_chatbot.reranker import rerank_if_needed
except ModuleNotFoundError:
    from rag30.multimodal_chatbot.ingestion import run_ingestion_pipeline, load_existing_index
    from rag30.multimodal_chatbot.retrieval import multi_query_retrieval
    from rag30.multimodal_chatbot.reranker import rerank_if_needed

load_dotenv(encoding="utf-8-sig")

for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace")

GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
IMAGE_MIME_TYPE = os.getenv("IMAGE_MIME_TYPE", "image/png")
MAX_IMAGES_TO_LLM = int(os.getenv("MAX_IMAGES_TO_LLM", "4"))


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


# =============================================================
# Extract raw data + source citation from chunk
# =============================================================

def extract_chunk_info(chunk: Document) -> dict:
    """
    Trich xuat du lieu goc va thong tin nguon cua chunk:
    - raw_text     : van ban goc
    - tables_html  : cac bang HTML nguyen ban
    - images_b64   : anh (neu co)
    - filename     : ten file PDF nguon
    - page_range   : "Page X" hoac "Pages X-Y"
    - title        : tieu de chunk
    """
    # Du lieu goc
    raw_text    = ""
    tables_html = []
    images_b64  = []
    if "original_content" in chunk.metadata:
        try:
            orig        = json.loads(chunk.metadata["original_content"])
            raw_text    = orig.get("raw_text", "")
            tables_html = orig.get("tables_html", [])
            images_b64  = orig.get("images_base64", [])
        except (json.JSONDecodeError, TypeError):
            pass
    # Thong tin nguon
    filename   = chunk.metadata.get("source_filename",  "Unknown file")
    page_range = chunk.metadata.get("source_page_range", "Page unknown")
    title      = chunk.metadata.get("source_title",      "")

    return {
        "raw_text":    raw_text,
        "tables_html": tables_html,
        "images_b64":  images_b64,
        "filename":    filename,
        "page_range":  page_range,
        "title":       title,
        "has_tables":  len(tables_html) > 0,
        "has_images":  len(images_b64)  > 0,
    }


def build_document_context(chunks: List[Document]) -> tuple:
    """
    Xay dung context RAW DATA de gui cho LLM.
    Moi Document duoc gan nhan [DOC X] de LLM trich dan.

    Returns: (context_text, citations_list, n_tables, n_images)
    """
    parts     = []
    citations = []   # [(doc_idx, filename, page_range, title)]
    n_tables  = 0
    n_images  = 0

    for i, chunk in enumerate(chunks, 1):
        info = extract_chunk_info(chunk)
        n_tables += len(info["tables_html"])
        n_images += len(info["images_b64"])

        # Nhan trich dan
        cite_label = f"[DOC {i}]"
        cite_info  = {
            "label":      cite_label,
            "filename":   info["filename"],
            "page_range": info["page_range"],
            "title":      info["title"],
        }
        citations.append(cite_info)

        # Header cua document (LLM se dung de trich dan)
        header = f"{cite_label} {info['filename']} | {info['page_range']}"
        if info["title"]:
            header += f" | Section: {info['title']}"

        parts.append("\n" + "="*55)
        parts.append(header)
        parts.append("="*55)

        # 1. Van ban goc
        if info["raw_text"].strip():
            parts.append("--- RAW TEXT ---")
            parts.append(info["raw_text"].strip())

        # 2. Bang HTML nguyen ban
        if info["tables_html"]:
            parts.append(f"--- TABLES ({len(info['tables_html'])} table(s)) ---")
            for j, tbl in enumerate(info["tables_html"], 1):
                parts.append(f"[Table {j}]")
                parts.append(tbl)

        # 3. Anh: chi gui raw image payload khi model ho tro vision
        if info["images_b64"]:
            parts.append(f"--- IMAGES ({len(info['images_b64'])} image(s)) ---")
            for j, _ in enumerate(info["images_b64"], 1):
                parts.append(
                    f"[Image {j}] Raw base64 is stored in metadata and will be sent "
                    "as image input when the configured LLM supports vision."
                )

    return "\n".join(parts), citations, n_tables, n_images


def collect_image_payloads(chunks: List[Document]) -> list[dict]:
    image_payloads = []
    for doc_idx, chunk in enumerate(chunks, 1):
        info = extract_chunk_info(chunk)
        for image_idx, image_b64 in enumerate(info["images_b64"], 1):
            image_payloads.append({
                "label": f"[DOC {doc_idx}] Image {image_idx}",
                "data_url": image_data_url(image_b64),
            })
    return image_payloads


def document_search_text(chunk: Document) -> str:
    info = extract_chunk_info(chunk)
    parts = [
        chunk.page_content,
        info["raw_text"],
        " ".join(info["tables_html"]),
        info["filename"],
        info["page_range"],
        info["title"],
    ]
    return "\n".join(part for part in parts if part).lower()


def table_request_problem(question: str, documents: List[Document]) -> str | None:
    table_refs = re.findall(r"\btable\s+\d+\b", question.lower())
    if not table_refs or not documents:
        return None

    all_text = "\n".join(document_search_text(doc) for doc in documents)
    has_any_tables = any(extract_chunk_info(doc)["tables_html"] for doc in documents)
    missing_refs = [ref for ref in table_refs if ref not in all_text]

    if missing_refs and not has_any_tables:
        files = sorted({doc.metadata.get("source_filename", "Unknown file") for doc in documents})
        shown_files = ", ".join(files[:8])
        if len(files) > 8:
            shown_files += f", ... ({len(files)} files total)"
        return (
            "I cannot answer this from the current index because the indexed documents "
            f"do not contain {', '.join(missing_refs)} and no tables were extracted into the index.\n\n"
            f"Indexed sources now: {shown_files}\n\n"
            "Ingest the document that contains the referenced table, then ask again."
        )

    return None


# =============================================================
# Answer Generation (raw data + citation instruction)
# =============================================================

def generate_answer(chunks: List[Document], query: str,
                    chat_history: List[dict], llm) -> str:
    """
    Sinh cau tra loi tu DU LIEU GOC.
    Yeu cau LLM trich dan [DOC X] (file + trang) trong cau tra loi.
    """
    context_text, citations, n_tables, n_images = build_document_context(chunks)
    image_payloads = collect_image_payloads(chunks)
    send_images = bool(image_payloads) and llm_supports_image_input(GROQ_MODEL)

    # Danh sach nguon de LLM biet
    source_list = "\nSOURCE INDEX:\n"
    for c in citations:
        source_list += f"  {c['label']} = {c['filename']} | {c['page_range']}"
        if c["title"]:
            source_list += f" | {c['title']}"
        source_list += "\n"

    # Lich su hoi thoai
    history_text = ""
    if chat_history:
        history_text = "\n--- CONVERSATION HISTORY ---"
        for m in chat_history[-4:]:
            role = "User" if m["role"] == "user" else "AI"
            history_text += f"\n{role}: {m['content']}"

    system_prompt = """You are a precise AI assistant. Answer based ONLY on the provided documents.

CRITICAL RULES:
1. Read RAW TEXT and HTML TABLES carefully - they contain complete original data
2. For every factual claim, cite the source using [DOC X] notation
3. At the end of your answer, add a "SOURCES" section listing each cited document with its file and page
4. For tables: quote exact cell values and numbers
5. The documents may be in Vietnamese, English, or both. Translate internally when needed.
6. Match the question language (Vietnamese or English)
7. If the question is in English and the evidence is in Vietnamese, answer in English using the Vietnamese evidence.
8. If information is truly insufficient after checking the provided documents, say so and cite which documents you checked
9. Use RAW TEXT and TABLES as primary evidence. If image inputs are attached, inspect them directly.

Citation format examples:
- "The accuracy is 94.5% [DOC 2]"
- "According to the report [DOC 1], revenue increased by 23%"
- At the end: SOURCES: [DOC 1] report.pdf | Page 5 | Section: Results"""

    user_prompt = f"""DOCUMENTS (raw original data):
{context_text}
{source_list}
{history_text}

QUESTION: {query}

ANSWER (include [DOC X] citations, end with SOURCES section):"""

    if image_payloads and not send_images:
        user_prompt += (
            "\n\nNOTE: The retrieved chunks contain image base64 in metadata, but the current "
            f"model ({GROQ_MODEL}) is not configured as a vision model. Answer image-specific "
            "questions only from RAW TEXT and TABLES. If those do not contain enough "
            "information, say that the image cannot be inspected with the current model."
        )

    if send_images:
        content = [{"type": "text", "text": user_prompt}]
        for payload in image_payloads[:MAX_IMAGES_TO_LLM]:
            content.append({"type": "text", "text": payload["label"]})
            content.append({
                "type": "image_url",
                "image_url": {"url": payload["data_url"]},
            })
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=content),
        ]
    else:
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ]
    return llm.invoke(messages).content


# =============================================================
# Chatbot Class
# =============================================================

class MultimodalRAGChatbot:
    def __init__(
        self,
        persist_directory: str  = "db/chroma_db",
        bm25_index_path:   str  = "multimodal_chatbot/bm25_index.pkl",
        n_queries:         int  = 3,
        rerank_threshold:  int  = 10,
        k_per_method:      int  = 10,
        verbose:           bool = True,
    ):
        self.persist_directory = persist_directory
        self.bm25_index_path   = bm25_index_path
        self.n_queries         = n_queries
        self.rerank_threshold  = rerank_threshold
        self.k_per_method      = k_per_method
        self.verbose           = verbose
        self.chat_history      = []
        self.vectorstore       = None
        self.bm25_index        = None
        self.all_documents     = None

        groq_key = os.getenv("GROQ_API_KEY")
        if not groq_key:
            print("WARNING: GROQ_API_KEY not found in .env")

        self.llm = ChatGroq(
            model=GROQ_MODEL,
            temperature=0.1,
            api_key=groq_key,
        )
        print(f"LLM     : Groq {GROQ_MODEL}")
        print(f"Embed   : HuggingFace all-MiniLM-L6-v2")
        print(f"Mode    : Embed summary -> LLM receives RAW data + source citation")

    def load_index(self):
        self.vectorstore, self.bm25_index, self.all_documents = load_existing_index(
            self.persist_directory, self.bm25_index_path
        )

    def ingest(self, pdf_path: str):
        self.vectorstore, self.bm25_index, self.all_documents = run_ingestion_pipeline(
            pdf_path, self.persist_directory, self.bm25_index_path
        )

    def chat(self, question: str) -> dict:
        if self.vectorstore is None:
            return {"answer": "No index loaded. Run ingestion first.", "error": True}

        problem = table_request_problem(question, self.all_documents or [])
        if problem:
            return {
                "answer": problem,
                "query_variations": [question],
                "n_chunks_before_rerank": 0,
                "n_chunks_after_rerank": 0,
                "reranked": False,
                "sources_used": [],
                "n_tables_sent": 0,
                "n_images_desc": 0,
            }

        # Step 1-3: Multi-query retrieval
        final_chunks, variations = multi_query_retrieval(
            question,
            self.vectorstore, self.bm25_index, self.all_documents,
            self.llm,
            n_queries=self.n_queries,
            k_per_method=self.k_per_method,
            verbose=self.verbose,
        )
        n_before = len(final_chunks)

        # Step 4: Cohere rerank
        final_chunks = rerank_if_needed(
            final_chunks, question,
            threshold=self.rerank_threshold,
            verbose=self.verbose,
        )
        n_after  = len(final_chunks)
        reranked = n_before > self.rerank_threshold

        # Thu thap thong tin nguon
        sources_used = []
        n_tables = 0
        n_images = 0
        for chunk in final_chunks:
            info = extract_chunk_info(chunk)
            sources_used.append({
                "filename":   info["filename"],
                "page_range": info["page_range"],
                "title":      info["title"],
            })
            n_tables += len(info["tables_html"])
            n_images += len(info["images_b64"])

        if self.verbose:
            print(f"\nGenerating answer from RAW DATA:")
            print(f"  Chunks : {n_after}")
            print(f"  Tables : {n_tables} HTML table(s)")
            print(f"  Images : {n_images} image(s)")
            print(f"  Sources:")
            for s in sources_used:
                print(f"    - {s['filename']} | {s['page_range']}" +
                      (f" | {s['title']}" if s["title"] else ""))

        # Step 6: Generate tu raw data
        answer = generate_answer(final_chunks, question, self.chat_history, self.llm)

        self.chat_history.append({"role": "user",      "content": question})
        self.chat_history.append({"role": "assistant",  "content": answer})

        return {
            "answer":                 answer,
            "query_variations":       variations,
            "n_chunks_before_rerank": n_before,
            "n_chunks_after_rerank":  n_after,
            "reranked":               reranked,
            "sources_used":           sources_used,
            "n_tables_sent":          n_tables,
            "n_images_desc":          n_images,
        }

    def reset_history(self):
        self.chat_history = []
        print("History cleared.")


# =============================================================
# CLI
# =============================================================

BANNER_TEMPLATE = """
=============================================================
  MULTIMODAL RAG CHATBOT
  LLM    : Groq {model}
  Embed  : HuggingFace all-MiniLM-L6-v2
  Search : Hybrid (Vector + BM25) + RRF (3 queries)
  Rerank : Cohere (when > 10 chunks)
  Output : Answer + Source citations (file + page)
=============================================================
Commands: /debug on|off  /reset  /exit
============================================================="""

SEP  = "=" * 60
THIN = "-" * 40


def print_debug(result: dict):
    print(THIN)
    print("DEBUG INFO:")
    print(f"  Query variations:")
    for i, q in enumerate(result["query_variations"], 1):
        print(f"    {i}. {q}")
    print(f"  Chunks before rerank  : {result['n_chunks_before_rerank']}")
    print(f"  Chunks after  rerank  : {result['n_chunks_after_rerank']}")
    cohere = "YES (applied)" if result["reranked"] else "NO  (<=10 chunks)"
    print(f"  Cohere Reranking      : {cohere}")
    print(f"  Tables sent to LLM    : {result.get('n_tables_sent', 0)} HTML table(s)")
    print(f"  Images in metadata    : {result.get('n_images_desc', 0)}")
    print(f"  Chunks retrieved from:")
    for i, s in enumerate(result.get("sources_used", []), 1):
        line = f"    [{i}] {s['filename']} | {s['page_range']}"
        if s["title"]:
            line += f" | {s['title']}"
        print(line)
    print(THIN)


def run_cli(chatbot: MultimodalRAGChatbot, show_debug: bool = True):
    print(BANNER_TEMPLATE.format(model=GROQ_MODEL))
    while True:
        try:
            user_input = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if not user_input:
            continue

        cmd = user_input.lower()
        if cmd == "/exit":
            print("Goodbye!"); break
        elif cmd == "/reset":
            chatbot.reset_history(); continue
        elif cmd == "/debug on":
            show_debug = True; chatbot.verbose = True
            print("Debug: ON"); continue
        elif cmd == "/debug off":
            show_debug = False; chatbot.verbose = False
            print("Debug: OFF"); continue

        print("\nProcessing...")
        result = chatbot.chat(user_input)

        if result.get("error"):
            print(f"\nERROR: {result['answer']}"); continue

        print("\n" + SEP)
        print("AI:")
        print(result["answer"])
        if show_debug:
            print_debug(result)
        print(SEP)


# =============================================================
# Entry Point
# =============================================================

def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="Multimodal RAG Chatbot with source citation",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python chatbot.py --ingest docs/report.pdf
  python chatbot.py
  python chatbot.py --ingest docs/file.pdf --chat
        """
    )
    parser.add_argument("--ingest",            type=str,  metavar="PDF_PATH")
    parser.add_argument("--chat",              action="store_true")
    parser.add_argument("--persist-dir",       default="db/chroma_db")
    parser.add_argument("--bm25-path",         default="multimodal_chatbot/bm25_index.pkl")
    parser.add_argument("--no-debug",          action="store_true")
    parser.add_argument("--rerank-threshold",  type=int, default=10)
    parser.add_argument("--k",                 type=int, default=10)
    parser.add_argument("--n-queries",         type=int, default=3)

    args = parser.parse_args()

    chatbot = MultimodalRAGChatbot(
        persist_directory=args.persist_dir,
        bm25_index_path=args.bm25_path,
        n_queries=args.n_queries,
        rerank_threshold=args.rerank_threshold,
        k_per_method=args.k,
        verbose=not args.no_debug,
    )

    if args.ingest:
        if not os.path.exists(args.ingest):
            print(f"ERROR: File not found: {args.ingest}"); sys.exit(1)
        chatbot.ingest(args.ingest)
        if not args.chat:
            print("\nIngestion done! Run without --ingest to chat."); return
    else:
        if not (os.path.exists(args.persist_dir) and os.path.exists(args.bm25_path)):
            print("ERROR: No index found.")
            print("  Run: python chatbot.py --ingest <pdf_path>")
            sys.exit(1)
        chatbot.load_index()

    run_cli(chatbot, show_debug=not args.no_debug)


if __name__ == "__main__":
    main()
