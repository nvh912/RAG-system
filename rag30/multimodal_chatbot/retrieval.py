"""
retrieval.py – Multi-query + Hybrid Search (Vector + BM25) + RRF
LLM: Groq llama-3.3-70b-versatile
"""

import os
import pickle
import re
import sys
from collections import defaultdict
from typing import List, Tuple

from langchain_core.documents import Document
from langchain_groq import ChatGroq
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
from dotenv import load_dotenv

load_dotenv(encoding="utf-8-sig")

for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace")


def generate_query_variations(original_query: str, llm, n_queries: int = 3) -> List[str]:
    """Sinh n câu hỏi biến thể"""
    prompt = f"""Generate {n_queries} search queries to retrieve documents about:
"{original_query}"

The document collection may contain Vietnamese, English, or mixed-language content.
If the user asks in English, include Vietnamese translations or Vietnamese keyword variants.
If the user asks in Vietnamese, include English translations or English keyword variants.
Use short retrieval-focused queries, not full answers.
Return exactly {n_queries} queries, one per line, no numbering."""

    response = llm.invoke(prompt)
    lines = [l.strip() for l in response.content.strip().split("\n") if l.strip()]

    queries = [original_query.strip()]
    for line in lines:
        cleaned = re.sub(r"^\d+[\.)\-]\s*", "", line).strip()
        if cleaned and len(cleaned) > 5 and cleaned not in queries:
            queries.append(cleaned)
        if len(queries) >= n_queries:
            break

    while len(queries) < n_queries:
        queries.append(original_query)

    return queries[:n_queries]


def vector_search(query: str, vectorstore, k: int = 10) -> List[Document]:
    return vectorstore.as_retriever(search_kwargs={"k": k}).invoke(query)


def tokenize_text(text: str) -> List[str]:
    return re.findall(r"\w+", text.lower(), flags=re.UNICODE)


def bm25_search(query: str, bm25_index, all_documents: List[Document],
                k: int = 10) -> List[Document]:
    scores = bm25_index.get_scores(tokenize_text(query))
    top_k  = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:k]
    return [all_documents[i] for i in top_k]


def reciprocal_rank_fusion(chunk_lists: List[List[Document]], k: int = 60) -> List[Document]:
    """RRF: score(d) = sum(1 / (k + rank_i(d)))"""
    rrf_scores  = defaultdict(float)
    unique_docs = {}

    for chunks in chunk_lists:
        for pos, chunk in enumerate(chunks, 1):
            cid = chunk.page_content
            if cid not in unique_docs:
                unique_docs[cid] = chunk
            rrf_scores[cid] += 1.0 / (k + pos)

    return sorted(unique_docs.values(),
                  key=lambda c: rrf_scores[c.page_content],
                  reverse=True)


def hybrid_search_rrf(query: str, vectorstore, bm25_index,
                      all_documents: List[Document],
                      k: int = 10, rrf_k: int = 60) -> List[Document]:
    """Hybrid = Vector + BM25, gộp bằng RRF"""
    vec  = vector_search(query, vectorstore, k=k)
    bm25 = bm25_search(query, bm25_index, all_documents, k=k)
    return reciprocal_rank_fusion([vec, bm25], k=rrf_k)


def multi_query_retrieval(
    original_query: str,
    vectorstore,
    bm25_index,
    all_documents: List[Document],
    llm,
    n_queries: int = 3,
    k_per_method: int = 10,
    rrf_k: int = 60,
    verbose: bool = True,
) -> Tuple[List[Document], List[str]]:
    """
    Full pipeline:
    1. Sinh n query biến thể
    2. Hybrid search mỗi query -> RRF per-query
    3. RRF global gộp tất cả
    """
    if verbose:
        print("\n" + "="*60)
        print("MULTI-QUERY RETRIEVAL")
        print("="*60)
        print(f"Query: {original_query}")
        print("\nGenerating query variations...")

    variations = generate_query_variations(original_query, llm, n_queries)

    if verbose:
        for i, q in enumerate(variations, 1):
            print(f"  {i}. {q}")

    per_query_results = []
    for i, q in enumerate(variations, 1):
        if verbose:
            print(f"\n[Query {i}] {q[:80]}...")
        fused = hybrid_search_rrf(q, vectorstore, bm25_index,
                                  all_documents, k=k_per_method, rrf_k=rrf_k)
        per_query_results.append(fused)
        if verbose:
            print(f"  -> {len(fused)} chunks (vector+BM25 RRF)")

    if verbose:
        print(f"\nRRF global ({n_queries} queries)...")

    final = reciprocal_rank_fusion(per_query_results, k=rrf_k)

    if verbose:
        print(f"  -> {len(final)} unique chunks total")
        print("\nTop 5:")
        for i, c in enumerate(final[:5], 1):
            print(f"  {i}. {c.page_content[:100]}...")

    return final, variations


# =============================================================
# Test / Demo
# =============================================================

def test_retrieval(
    query: str = "What are the key features of AI?",
    persist_directory: str = "db/chroma_db",
    bm25_index_path: str = "multimodal_chatbot/bm25_index.pkl",
    n_queries: int = 3,
):
    """Load index và test retrieval pipeline"""
    print("="*60)
    print("TESTING RETRIEVAL PIPELINE")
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

    # Initialize LLM
    print("\nInitializing LLM...")
    try:
        llm = ChatGroq(
            model="llama-3.3-70b-versatile",
            temperature=0,
            api_key=os.getenv("GROQ_API_KEY"),
        )
        print("  ✓ Groq LLM ready")
    except Exception as e:
        print(f"  ✗ Error initializing LLM: {e}")
        return

    # Run retrieval
    print(f"\nRunning multi-query retrieval with query: '{query}'")
    try:
        results, variations = multi_query_retrieval(
            original_query=query,
            vectorstore=vectorstore,
            bm25_index=bm25_index,
            all_documents=all_documents,
            llm=llm,
            n_queries=n_queries,
            k_per_method=5,
            rrf_k=60,
            verbose=True,
        )
        print(f"\n✓ Retrieval successful! Got {len(results)} results")
    except Exception as e:
        print(f"\n✗ Error during retrieval: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Test retrieval pipeline")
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
        "--n-queries",
        type=int,
        default=3,
        help="Number of query variations",
    )

    args = parser.parse_args()

    test_retrieval(
        query=args.query,
        persist_directory=args.persist_dir,
        bm25_index_path=args.bm25_path,
        n_queries=args.n_queries,
    )
