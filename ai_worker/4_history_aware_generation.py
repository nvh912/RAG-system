import sys
import os
import re
from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from langchain_core.documents import Document
from langchain_groq import ChatGroq
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.retrievers import BM25Retriever
from langchain_classic.retrievers import EnsembleRetriever

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
load_dotenv()

# 1. Kết nối cơ sở dữ liệu tài liệu
persistent_directory = "db/chroma_db"
embeddings = HuggingFaceEmbeddings(
    model_name="all-MiniLM-L6-v2",
    model_kwargs={"local_files_only": True},
)
db = Chroma(persist_directory=persistent_directory, embedding_function=embeddings)

# 2. Cài đặt mô hình AI (Groq LLaMA 3.3 70B)
model = ChatGroq(model="llama-3.3-70b-versatile", temperature=0)


# 3. Khởi tạo Bộ tìm kiếm kết hợp (Hybrid Retriever) - CHỈ CHẠY 1 LẦN DUY NHẤT
def init_hybrid_retriever(vector_store, k=4):
    # Bộ truy xuất Vector (Chroma)
    retriever_chroma = vector_store.as_retriever(
        search_type="similarity", search_kwargs={"k": k}
    )

    # Bộ truy xuất từ khóa (BM25) - Lấy toàn bộ dữ liệu từ DB để đảm bảo chính xác
    db_data = vector_store.get()
    if not db_data['documents']:
        raise ValueError("Cơ sở dữ liệu Chroma trống!")
        
    all_docs = [
        Document(page_content=text, metadata=meta or {}) 
        for text, meta in zip(db_data['documents'], db_data['metadatas'])
    ]
    retriever_bm25 = BM25Retriever.from_documents(all_docs)
    retriever_bm25.k = k

    # Trộn kết quả tự động bằng thuật toán RRF với tỷ lệ 70/30
    ensemble_retriever = EnsembleRetriever(
        retrievers=[retriever_chroma, retriever_bm25],
        weights=[0.7, 0.3]
    )
    return ensemble_retriever

# Khởi tạo sẵn retriever toàn cục
GLOBAL_RETRIEVER = init_hybrid_retriever(db, k=4)

# Biến lưu trữ lịch sử cuộc trò chuyện
chat_history = []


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


def ask_question(user_question):
    print(f"\n--- Bạn đã hỏi: {user_question} ---")
    
    # Bước 1: Chuẩn hóa câu hỏi dựa vào lịch sử trò chuyện (Nếu có)
    if chat_history:
        messages = [
            SystemMessage(content="Dựa vào lịch sử trò chuyện, hãy viết lại câu hỏi mới thành một câu hỏi độc lập để tìm kiếm tài liệu. Chỉ trả về câu hỏi đã viết lại, giữ nguyên tên riêng và thuật ngữ kỹ thuật theo ngôn ngữ gốc nếu có."),
        ] + chat_history + [
            HumanMessage(content=f"New question: {user_question}")
        ]
        
        result = model.invoke(messages)
        search_question = result.content.strip()
        print(f"Từ khóa tìm kiếm thực tế: {search_question}")
    else:
        search_question = user_question
    
    # Bước 2: Tìm kiếm tài liệu bằng bộ retriever đã khởi tạo sẵn
    docs = GLOBAL_RETRIEVER.invoke(search_question)[:4]
    
    print(f"Tìm thấy {len(docs)} tài liệu liên quan:")
    for i, doc in enumerate(docs, 1):
        lines = doc.page_content.split('\n')[:2]
        preview = '\n'.join(lines)
        print(f"   {format_source(doc, i)}: {preview}...")
    
    # Bước 3: Tạo Prompt cuối cùng kèm ngữ cảnh
    context_text = format_docs_with_sources(docs)
    combined_input = f"""Dựa trên các tài liệu sau, hãy trả lời câu hỏi theo cùng ngôn ngữ với câu hỏi của người dùng: {user_question}

    Documents:
    {context_text}

    Chỉ sử dụng thông tin có trong các tài liệu trên. Câu trả lời phải dùng cùng ngôn ngữ với câu hỏi của người dùng.
    Chỉ trả lời trực tiếp câu hỏi, không liệt kê thông tin không liên quan.
    Với mỗi ý quan trọng, hãy trích dẫn nguồn ngay sau câu bằng đúng mã nguồn như [Nguồn 1], [Nguồn 2]. Bắt buộc dùng dấu ngoặc vuông.
    Không tự viết lại tên file, trang, hoặc vị trí ký tự trong phần trả lời.
    Câu hỏi cần trả lời: {user_question}
    Nếu không tìm thấy câu trả lời trong tài liệu, hãy nói: "Tôi không có đủ thông tin trong tài liệu được cung cấp để trả lời câu hỏi này."
    """
    
    # Bước 4: Gọi Model để lấy câu trả lời
    messages = [
        SystemMessage(content="Bạn là trợ lý AI hữu ích, trả lời dựa trên tài liệu được cung cấp và lịch sử trò chuyện. Luôn trả lời cùng ngôn ngữ với câu hỏi của người dùng và luôn trích dẫn nguồn khi sử dụng thông tin từ tài liệu."),
    ] + chat_history + [
        HumanMessage(content=combined_input)
    ]
    
    result = model.invoke(messages)
    answer_content = normalize_citations(result.content.strip())
    used_source_numbers = extract_used_source_numbers(answer_content)
    answer = f"{answer_content}\n\n{format_sources_list(docs, used_source_numbers)}"
    
    # Bước 5: Lưu lượt hội thoại này vào lịch sử
    chat_history.append(HumanMessage(content=user_question))
    chat_history.append(AIMessage(content=answer))
    
    # Giới hạn lịch sử lưu trữ (Ví dụ chỉ nhớ 6 lượt gần nhất để tránh tràn context)
    if len(chat_history) > 12: 
        chat_history.pop(0)
        chat_history.pop(0)
        
    print(f"\nTrả lời: {answer}")
    return answer


def start_chat():
    print("Chào bạn! Tôi là trợ lý RAG. Gõ 'quit' để thoát chương trình.")
    while True:
        question = input("\nCâu hỏi của bạn: ")
        if question.lower() == 'quit':
            print("Tạm biệt!")
            break
        if not question.strip():
            continue
            
        ask_question(question)


if __name__ == "__main__":
    start_chat()
