"""
reranker.py – Cohere Reranker (optional, căn cứ số lượng chunks)

Logic:
- Nếu số chunk <= threshold (mặc định 10): đưa thẳng cho LLM
- Nếu số chunk > threshold: dùng Cohere rerank -> lấy top-10 -> đưa cho LLM
"""

import argparse
import os
import pickle
import sys
from typing import List

from langchain_core.documents import Document
from langchain_cohere import CohereRerank
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
from dotenv import load_dotenv

load_dotenv(encoding="utf-8-sig")

for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace")


def rerank_if_needed(
    chunks: List[Document],
    query: str,
    threshold: int = 10,
    top_n: int = 10,
    model: str = "rerank-multilingual-v3.0",
    verbose: bool = True
) -> List[Document]:
    """
    Áp dụng Cohere reranking chỉ khi số chunks vượt ngưỡng.

    Args:
        chunks: Danh sách chunks từ retrieval
        query: Câu hỏi gốc
        threshold: Ngưỡng số chunks (mặc định 10)
        top_n: Số chunks trả về sau reranking
        model: Cohere rerank model
        verbose: In thông tin debug

    Returns:
        Danh sách chunks (đã rerank nếu cần)
    """
    n_chunks = len(chunks)

    if verbose:
        print(f"\nSo chunks sau RRF: {n_chunks}")

    if n_chunks <= threshold:
        if verbose:
            print(f"  -> {n_chunks} <= {threshold} chunks: dua thang cho LLM (khong rerank)")
        return chunks
    else:
        if verbose:
            print(f"  -> {n_chunks} > {threshold} chunks: ap dung Cohere Reranking...")

        co_api_key = os.getenv("COHERE_API_KEY") or os.getenv("CO_API_KEY")
        if not co_api_key:
            if verbose:
                print("  WARNING: COHERE_API_KEY khong tim thay. Bo qua reranking.")
            return chunks[:top_n]

        try:
            reranker = CohereRerank(
                model=model,
                top_n=top_n,
                cohere_api_key=co_api_key
            )
            reranked = reranker.compress_documents(chunks, query)

            if verbose:
                print(f"  -> Reranking hoan thanh: {n_chunks} -> {len(reranked)} chunks")
                print("  Top 3 sau reranking:")
                for i, doc in enumerate(reranked[:3], 1):
                    print(f"    {i}. {doc.page_content[:100]}...")

            return reranked

        except Exception as e:
            if verbose:
                print(f"  ERROR Reranking that bai: {e}. Dung top-{top_n} tu RRF.")
            return chunks[:top_n]


# =============================================================
# Test / Demo
# =============================================================

def test_reranker(
    query: str = "What are the key features of AI?",
    persist_directory: str = "db/chroma_db",
    bm25_index_path: str = "multimodal_chatbot/bm25_index.pkl",
    threshold: int = 10,
):
    """Load index và test reranking pipeline"""
    print("="*60)
    print("TESTING RERANKER PIPELINE")
    print("="*60)

    # Load Chroma vector store
    print("\nLoading Chroma vector store...")
    try:
        embedding_model = HuggingFaceEmbeddings(
            model_name="sentence-transformers/all-MiniLM-L6-v2",
            model_kwargs={"device": "cpu", "local_files_only": True},
            encode_kwargs={"normalize_embeddings": True},
        )
        vectorstore = Chroma(
            persist_directory=persist_directory,
            embedding_function=embedding_model,
            collection_metadata={"hnsw:space": "cosine"},
        )
        print(f"  ✓ Loaded from {persist_directory}")
    except Exception as e:
        print(f"  ✗ Error loading Chroma: {e}")
        return

    # Load BM25 index
    print("\nLoading BM25 index...")
    try:
        with open(bm25_index_path, "rb") as f:
            data = pickle.load(f)
        bm25_index = data["bm25"]
        all_documents = data["documents"]
        print(f"  ✓ Loaded {len(all_documents)} documents from {bm25_index_path}")
    except Exception as e:
        print(f"  ✗ Error loading BM25: {e}")
        return

    # Get chunks from vector search
    print(f"\nSearching with query: '{query}'")
    try:
        chunks = vectorstore.as_retriever(search_kwargs={"k": 20}).invoke(query)
        print(f"  ✓ Found {len(chunks)} chunks from vector search")
    except Exception as e:
        print(f"  ✗ Error during vector search: {e}")
        return

    # Test reranking
    print(f"\nTesting reranker (threshold={threshold})...")
    try:
        reranked = rerank_if_needed(
            chunks=chunks,
            query=query,
            threshold=threshold,
            top_n=10,
            verbose=True,
        )
        print(f"\n✓ Reranking completed! Final result: {len(reranked)} chunks")
    except Exception as e:
        print(f"\n✗ Error during reranking: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Test reranker pipeline")
    parser.add_argument(
        "--query",
        default="What are the key features of AI?",
        help="Query to test",
    )
    parser.add_argument(
        "--persist-dir",
        default="db/chroma_db",
        help="Chroma persistence directory",
    )
    parser.add_argument(
        "--bm25-path",
        default="multimodal_chatbot/bm25_index.pkl",
        help="BM25 index path",
    )
    parser.add_argument(
        "--threshold",
        type=int,
        default=10,
        help="Reranking threshold",
    )

    args = parser.parse_args()

    test_reranker(
        query=args.query,
        persist_directory=args.persist_dir,
        bm25_index_path=args.bm25_path,
        threshold=args.threshold,
    )
