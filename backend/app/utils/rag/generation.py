import os
import re
import json
import pickle
from collections import defaultdict
from typing import List, Tuple

from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from langchain_qdrant import QdrantVectorStore
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_groq import ChatGroq
from langchain_cohere import CohereRerank
from langchain_core.documents import Document
from rank_bm25 import BM25Okapi
from qdrant_client.http import models

from backend.app.utils.qdrant.qdrant_client import get_qdrant_client, COLLECTION_NAME, ensure_collection_exists

# --- Setup ---
BM25_INDEX_PATH = "/app/backend/data/bm25_index.pkl"

embeddings = HuggingFaceEmbeddings(
    model_name="all-MiniLM-L6-v2",
    model_kwargs={"local_files_only": False},
)

def get_vector_store():
    ensure_collection_exists()
    return QdrantVectorStore(
        client=get_qdrant_client(),
        collection_name=COLLECTION_NAME,
        embedding=embeddings,
    )

def load_bm25_index():
    if not os.path.exists(BM25_INDEX_PATH):
        return None, []
    try:
        with open(BM25_INDEX_PATH, "rb") as f:
            data = pickle.load(f)
        return data["bm25"], data["documents"]
    except Exception as e:
        print(f"Error loading BM25 index: {e}")
        return None, []

# --- Formatting ---
def format_source(doc, index):
    source = doc.metadata.get("source", "unknown")
    page = doc.metadata.get("page")
    source = re.sub(r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}_', '', source)
    if page is not None:
        return f"Nguồn {index}: {source} (trang {int(page) + 1})"
    return f"Nguồn {index}: {source}"

def format_docs_with_sources(docs):
    return "\n\n".join(
        f"[Nguồn {i}]\nThông tin nguồn: {format_source(doc, i)}\nNội dung:\n{doc.page_content}"
        for i, doc in enumerate(docs, 1)
    )

def extract_used_source_numbers(answer):
    return sorted({int(number) for number in re.findall(r"\[Nguồn\s+(\d+)\]", answer)})

def format_sources_list(docs, used_source_numbers=None):
    selected_sources = [
        (i, doc)
        for i, doc in enumerate(docs, 1)
        if used_source_numbers is None or i in used_source_numbers
    ]
    if not selected_sources:
        return ""
    return "\n\n**Nguồn tham khảo:**\n" + "\n".join(
        f"- {format_source(doc, i)}"
        for i, doc in selected_sources
    )

# --- Multi-Query & Hybrid Search ---
def generate_query_variations(original_query: str, llm, n_queries: int = 3) -> List[str]:
    prompt = f"""Generate {n_queries} search queries to retrieve documents about: "{original_query}"
Return exactly {n_queries} queries, one per line, no numbering. If Vietnamese, include English variants."""
    try:
        response = llm.invoke([HumanMessage(content=prompt)])
        lines = [l.strip() for l in response.content.strip().split("\n") if l.strip()]
        queries = [original_query.strip()]
        for line in lines:
            cleaned = re.sub(r"^\d+[\.)\-]\s*", "", line).strip()
            if cleaned and len(cleaned) > 5 and cleaned not in queries:
                queries.append(cleaned)
            if len(queries) >= n_queries: break
        while len(queries) < n_queries: queries.append(original_query)
        return queries[:n_queries]
    except Exception:
        return [original_query]

def tokenize_text(text: str) -> List[str]:
    return re.findall(r"\w+", text.lower(), flags=re.UNICODE)

def bm25_search(query: str, bm25_index, all_documents: List[Document], document_ids: List[int], k: int = 10) -> List[Document]:
    if not bm25_index: return []
    scores = bm25_index.get_scores(tokenize_text(query))
    top_k = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
    results = []
    for i in top_k:
        doc = all_documents[i]
        if doc.metadata.get("document_id") in document_ids:
            results.append(doc)
        if len(results) >= k: break
    return results

def vector_search(query: str, vectorstore, document_ids: List[int], k: int = 10) -> List[Document]:
    qdrant_filter = models.Filter(must=[models.FieldCondition(key="metadata.document_id", match=models.MatchAny(any=document_ids))])
    retriever = vectorstore.as_retriever(search_type="similarity", search_kwargs={"k": k, "filter": qdrant_filter})
    return retriever.invoke(query)

def reciprocal_rank_fusion(chunk_lists: List[List[Document]], k: int = 60) -> List[Document]:
    rrf_scores = defaultdict(float)
    unique_docs = {}
    for chunks in chunk_lists:
        for pos, chunk in enumerate(chunks, 1):
            cid = chunk.page_content
            if cid not in unique_docs: unique_docs[cid] = chunk
            rrf_scores[cid] += 1.0 / (k + pos)
    return sorted(unique_docs.values(), key=lambda c: rrf_scores[c.page_content], reverse=True)

def hybrid_search_rrf(query: str, vectorstore, bm25_index, all_documents: List[Document], document_ids: List[int], k: int = 10, rrf_k: int = 60) -> List[Document]:
    vec = vector_search(query, vectorstore, document_ids, k=k)
    bm25 = bm25_search(query, bm25_index, all_documents, document_ids, k=k)
    return reciprocal_rank_fusion([vec, bm25], k=rrf_k)

def rerank_if_needed(chunks: List[Document], query: str, threshold: int = 10, top_n: int = 10) -> List[Document]:
    if len(chunks) <= threshold: return chunks[:top_n]
    co_api_key = os.getenv("COHERE_API_KEY")
    if not co_api_key: return chunks[:top_n]
    try:
        reranker = CohereRerank(model="rerank-multilingual-v3.0", top_n=top_n, cohere_api_key=co_api_key)
        return reranker.compress_documents(chunks, query)
    except Exception as e:
        print(f"Reranking failed: {e}")
        return chunks[:top_n]

# --- Main Generator ---
async def generate_rag_response_stream(question: str, document_ids: list[int], chat_history_db: list):
    chat_history = []
    for msg in chat_history_db:
        if msg.role == "user": chat_history.append(HumanMessage(content=msg.content))
        elif msg.role == "assistant": chat_history.append(AIMessage(content=msg.content))

    model = ChatGroq(model="llama-3.3-70b-versatile", temperature=0)
    vectorstore = get_vector_store()
    bm25_index, all_documents = load_bm25_index()

    variations = generate_query_variations(question, model, n_queries=3)
    per_query_results = []
    
    for q in variations:
        fused = hybrid_search_rrf(q, vectorstore, bm25_index, all_documents, document_ids, k=5, rrf_k=60)
        per_query_results.append(fused)
        
    final_chunks = reciprocal_rank_fusion(per_query_results, k=60)
    reranked_chunks = rerank_if_needed(final_chunks, question, threshold=10, top_n=10)

    context_text = format_docs_with_sources(reranked_chunks)
    combined_input = f"""Dựa trên các tài liệu sau, hãy trả lời câu hỏi theo cùng ngôn ngữ với câu hỏi của người dùng: {question}

    Documents:
    {context_text}

    Chỉ sử dụng thông tin có trong các tài liệu trên. Câu trả lời phải dùng cùng ngôn ngữ với câu hỏi của người dùng.
    Chỉ trả lời trực tiếp câu hỏi, không liệt kê thông tin không liên quan.
    Với mỗi ý quan trọng, hãy trích dẫn nguồn ngay sau câu bằng đúng mã nguồn như [Nguồn 1], [Nguồn 2]. Bắt buộc dùng dấu ngoặc vuông.
    Nếu không tìm thấy câu trả lời trong tài liệu, hãy nói: "Tôi không có đủ thông tin trong tài liệu được cung cấp để trả lời câu hỏi này."
    """

    final_messages = [SystemMessage(content="Bạn là trợ lý AI hữu ích. Luôn trả lời cùng ngôn ngữ với câu hỏi của người dùng và luôn trích dẫn nguồn.")] + chat_history[-6:] + [HumanMessage(content=combined_input)]

    full_response = ""
    async for chunk in model.astream(final_messages):
        if chunk.content:
            full_response += chunk.content
            yield chunk.content

    used_numbers = extract_used_source_numbers(full_response)
    if used_numbers:
        sources_text = format_sources_list(reranked_chunks, used_numbers)
        if sources_text: yield sources_text
