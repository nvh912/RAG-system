from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.retrievers import BM25Retriever
from langchain_classic.retrievers import EnsembleRetriever
from langchain_core.documents import Document
from dotenv import load_dotenv

load_dotenv()

persistent_directory = "db/chroma_db"

# Load embeddings and vector store
embedding_model = HuggingFaceEmbeddings(
    model_name="all-MiniLM-L6-v2",
    model_kwargs={"local_files_only": True},
)

db = Chroma(
    persist_directory=persistent_directory,
    embedding_function=embedding_model,
    collection_metadata={"hnsw:space": "cosine"}  
)

def get_retriever(vector_store, k=4):
    """
    Kết hợp Chroma retriever (vector) và BM25 retriever (từ khóa)
    sử dụng thuật toán Reciprocal Rank Fusion (RRF) chuẩn.
    """
    # 1. Vector Retriever (Chroma)
    retriever_chroma = vector_store.as_retriever(
        search_type="similarity", search_kwargs={"k": k}
    )

    # 2. Keyword Retriever (BM25)
    # Lấy TOÀN BỘ tài liệu từ Chroma để BM25 tính toán chính xác tần suất từ vựng
    db_data = vector_store.get()
    
    # Tạo lại danh sách Document object từ dữ liệu thô
    all_docs = [
        Document(page_content=text, metadata=meta or {}) 
        for text, meta in zip(db_data['documents'], db_data['metadatas'])
    ]
    
    retriever_bm25 = BM25Retriever.from_documents(all_docs)
    retriever_bm25.k = k

    # 3. Kết hợp tự động bằng EnsembleRetriever (Tự động áp dụng RRF)
    ensemble_retriever = EnsembleRetriever(
        retrievers=[retriever_chroma, retriever_bm25],
        weights=[0.7, 0.3] # 70% trọng số cho ngữ nghĩa, 30% cho từ khóa chính xác
    )
    
    return ensemble_retriever

# Search for relevant documents
query = "How much did Microsoft pay to acquire GitHub?"

retriever = get_retriever(db, k=5)
# Sử dụng phương thức .invoke() chuẩn của LangChain thay vì gọi trực tiếp như hàm
relevant_docs = retriever.invoke(query) 

print(f"User Query: {query}")
# Display results
print("--- Context ---")
for i, doc in enumerate(relevant_docs, 1):
    print(f"Document {i}:\n{doc.page_content}\n")

# Synthetic Questions: 

# 1. "What was NVIDIA's first graphics accelerator called?"
# 2. "Which company did NVIDIA acquire to enter the mobile processor market?"
# 3. "What was Microsoft's first hardware product release?"
# 4. "How much did Microsoft pay to acquire GitHub?"
# 5. "In what year did Tesla begin production of the Roadster?"
# 6. "Who succeeded Ze'ev Drori as CEO in October 2008?"
# 7. "What was the name of the autonomous spaceport drone ship that achieved the first successful sea landing?"
# 8. "What was the original name of Microsoft before it became Microsoft?"
