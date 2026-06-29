import sys
import os
import re
from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.documents import Document
from langchain_groq import ChatGroq
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.retrievers import BM25Retriever
from langchain_classic.retrievers import EnsembleRetriever

# Cấu hình mã hóa đầu ra chống lỗi hiển thị trên Windows Terminal
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Tải cấu hình môi trường (.env)
load_dotenv()

persistent_directory = "db/chroma_db"

# 1. Khởi tạo mô hình nhúng (Embeddings)
embedding_model = HuggingFaceEmbeddings(
    model_name="all-MiniLM-L6-v2",
    model_kwargs={"local_files_only": True},
)

# 2. Kết nối tới cơ sở dữ liệu Vector ChromaDB
db = Chroma(
    persist_directory=persistent_directory,
    embedding_function=embedding_model,
    collection_metadata={"hnsw:space": "cosine"}  
)

# 3. Khởi tạo mô hình ngôn ngữ lớn Groq (LLaMA 3.3 70B)
model = ChatGroq(model="llama-3.3-70b-versatile", temperature=0)


def get_hybrid_retriever(vector_store, k=5):
    """
    Kết hợp Chroma retriever (Tìm kiếm vector ngữ nghĩa) và BM25 retriever (Tìm kiếm từ khóa chính xác)
    sử dụng thuật toán trộn Reciprocal Rank Fusion (RRF) chuẩn với tỷ lệ trọng số 7:3.
    """
    # Khởi tạo Vector-based retriever (Chroma)
    retriever_chroma = vector_store.as_retriever(
        search_type="similarity", search_kwargs={"k": k}
    )

    # Khởi tạo Keyword-based retriever (BM25)
    # Lấy toàn bộ tài liệu từ cơ sở dữ liệu Chroma để tính toán tần suất từ (IDF) chính xác nhất
    db_data = vector_store.get()
    
    if not db_data['documents']:
        raise ValueError("Cơ sở dữ liệu ChromaDB đang trống! Vui lòng chạy pipeline nạp dữ liệu trước.")
        
    all_docs = [
        Document(page_content=text, metadata=meta or {}) 
        for text, meta in zip(db_data['documents'], db_data['metadatas'])
    ]
    
    retriever_bm25 = BM25Retriever.from_documents(all_docs)
    retriever_bm25.k = k

    # Tạo bộ truy xuất kết hợp (Ensemble) sử dụng thuật toán RRF của LangChain
    ensemble_retriever = EnsembleRetriever(
        retrievers=[retriever_chroma, retriever_bm25],
        weights=[0.7, 0.3]  # Trọng số 70% cho ngữ nghĩa và 30% cho từ khóa chính xác
    )
    
    return ensemble_retriever


def format_source(doc, index):
    source = doc.metadata.get("source", "unknown")
    source_name = os.path.basename(source)
    page = doc.metadata.get("page")
    start_index = doc.metadata.get("start_index")

    parts = [f"Nguồn {index}", f"file: {source_name}"]
    if page is not None:
        parts.append(f"trang: {int(page) + 1}")
    if start_index is not None:
        parts.append(f"vị trí ký tự: {start_index}")

    return "; ".join(parts)


def format_sources_list(docs, used_source_numbers=None):
    selected_sources = [
        (i, doc)
        for i, doc in enumerate(docs, 1)
        if used_source_numbers is None or i in used_source_numbers
    ]
    if not selected_sources:
        selected_sources = list(enumerate(docs, 1))

    return "Nguồn tham khảo chi tiết:\n" + "\n".join(
        f"- {format_source(doc, i)}"
        for i, doc in selected_sources
    )


def format_docs_with_sources(docs):
    return "\n\n".join(
        f"[Nguồn {i}]\nThông tin nguồn: {format_source(doc, i)}\nNội dung:\n{doc.page_content}"
        for i, doc in enumerate(docs, 1)
    )


def normalize_citations(answer):
    return re.sub(r"\(Nguồn\s+(\d+)\)", r"[Nguồn \1]", answer)


def extract_used_source_numbers(answer):
    return sorted({int(number) for number in re.findall(r"\[Nguồn\s+(\d+)\]", answer)})


# --- Bắt đầu quy trình xử lý câu hỏi ---

query = "How much did Microsoft pay to acquire GitHub?"

# Khởi tạo retriever kết hợp (Lấy top k tài liệu tốt nhất)
retriever = get_hybrid_retriever(db, k=5)
relevant_docs = retriever.invoke(query)[:5]

print(f"User Query: {query}")
print("--- Context ---")
for i, doc in enumerate(relevant_docs, 1):
    print(f"{format_source(doc, i)}:\n{doc.page_content}\n")


# Tạo cấu trúc Prompt tiêm ngữ cảnh tài liệu vào câu hỏi
context_text = format_docs_with_sources(relevant_docs)
combined_input = f"""Dựa trên các tài liệu sau, hãy trả lời câu hỏi theo cùng ngôn ngữ với câu hỏi của người dùng: {query}

Documents:
{context_text}

Chỉ sử dụng thông tin có trong các tài liệu trên. Câu trả lời phải dùng cùng ngôn ngữ với câu hỏi của người dùng.
Chỉ trả lời trực tiếp câu hỏi, không liệt kê thông tin không liên quan.
Với mỗi ý quan trọng, hãy trích dẫn nguồn ngay sau câu bằng đúng mã nguồn như [Nguồn 1], [Nguồn 2]. Bắt buộc dùng dấu ngoặc vuông.
Không tự viết lại tên file, trang, hoặc vị trí ký tự trong phần trả lời.
Câu hỏi cần trả lời: {query}
Nếu không tìm thấy câu trả lời trong tài liệu, hãy nói: "Tôi không có đủ thông tin trong tài liệu được cung cấp để trả lời câu hỏi này."
"""

# Định nghĩa các Message truyền vào mô hình hội thoại ChatOllama
messages = [
    SystemMessage(content="Bạn là trợ lý AI hữu ích. Luôn trả lời cùng ngôn ngữ với câu hỏi của người dùng và luôn trích dẫn nguồn khi sử dụng thông tin từ tài liệu."),
    HumanMessage(content=combined_input),
]

# Triệu gọi mô hình AI sinh câu trả lời từ prompt ngữ cảnh
print("--- Generating Response ---")
result = model.invoke(messages)
answer_content = normalize_citations(result.content.strip())
used_source_numbers = extract_used_source_numbers(answer_content)
answer = f"{answer_content}\n\n{format_sources_list(relevant_docs, used_source_numbers)}"

# Hiển thị câu trả lời cuối cùng từ mô hình LLM
print("\n--- Generated Response ---")
print(answer)
