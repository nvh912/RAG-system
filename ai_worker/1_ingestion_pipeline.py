import os
import re
import sys
import shutil
from langchain_community.document_loaders import TextLoader, DirectoryLoader, PyPDFLoader, Docx2txtLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_chroma import Chroma
from dotenv import load_dotenv

load_dotenv()
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

def load_documents(docs_path="docs"):
    """Load all documents (.txt, .pdf, .docx) from the docs directory"""
    print(f"Loading documents from {docs_path}...")
    
    # Check if docs directory exists
    if not os.path.exists(docs_path):
        raise FileNotFoundError(f"The directory {docs_path} does not exist. Please create it and add your company files.")
    
    documents = []
    
    # Load .txt files
    print("  Loading .txt files...")
    txt_loader = DirectoryLoader(
        path=docs_path,
        glob="*.txt",
        loader_cls=TextLoader,
        loader_kwargs={"encoding": "utf-8"}
    )
    try:
        txt_docs = txt_loader.load()
        documents.extend(txt_docs)
        print(f"    ✓ Loaded {len(txt_docs)} .txt files")
    except Exception as e:
        print(f"    ✗ Error loading .txt files: {e}")
    
    # Load .pdf files
    print("  Loading .pdf files...")
    pdf_loader = DirectoryLoader(
        path=docs_path,
        glob="*.pdf",
        loader_cls=PyPDFLoader
    )
    try:
        pdf_docs = pdf_loader.load()
        documents.extend(pdf_docs)
        print(f"    ✓ Loaded {len(pdf_docs)} .pdf files")
    except Exception as e:
        print(f"    ✗ Error loading .pdf files: {e}")
    
    # Load .docx files
    print("  Loading .docx files...")
    docx_loader = DirectoryLoader(
        path=docs_path,
        glob="*.docx",
        loader_cls=Docx2txtLoader
    )
    try:
        docx_docs = docx_loader.load()
        documents.extend(docx_docs)
        print(f"    ✓ Loaded {len(docx_docs)} .docx files")
    except Exception as e:
        print(f"    ✗ Error loading .docx files: {e}")
    
    if len(documents) == 0:
        raise FileNotFoundError(f"No documents found in {docs_path}. Please add .txt, .pdf, or .docx files.")
    
    print(f"\n Total documents loaded: {len(documents)}\n")
    
    for i, doc in enumerate(documents[:3]):  # Show first 3 documents
        print(f"Document {i+1}:")
        print(f"  Source: {doc.metadata['source']}")
        print(f"  Content length: {len(doc.page_content)} characters")
        print(f"  Content preview: {doc.page_content[:100]}...")
        print()
    
    return documents

def split_documents(documents, chunk_size=1200, chunk_overlap=200):
    print("Splitting documents into chunks...")
    
    SEPARATORS = ["\n#{1,6} ", "```\n", "\n\n", "\n", " "]
    
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        add_start_index=True,
        strip_whitespace=True,
        separators=SEPARATORS,
    )
    
    chunks = text_splitter.split_documents(documents)
    
    if chunks:
    
        for i, chunk in enumerate(chunks[:5]):
            print(f"\n--- Chunk {i+1} ---")
            print(f"Source: {chunk.metadata['source']}")
            print(f"Length: {len(chunk.page_content)} characters")
            print(f"Content:")
            print(chunk.page_content)
            print("-" * 50)
        
        if len(chunks) > 5:
            print(f"\n... and {len(chunks) - 5} more chunks")
    
    return chunks

def create_vector_store(chunks, persist_directory="db/chroma_db"):
    """Create and persist ChromaDB vector store"""
    print("Creating embeddings and storing in ChromaDB...")
    
    embedding_model = HuggingFaceEmbeddings(
        model_name="all-MiniLM-L6-v2",
        model_kwargs={"local_files_only": True},
    )
    
    # Create ChromaDB vector store
    print("--- Creating vector store ---")
    vectorstore = Chroma.from_documents(
        documents=chunks,
        embedding=embedding_model,
        persist_directory=persist_directory, 
        collection_metadata={"hnsw:space": "cosine"}
    )
    print("--- Finished creating vector store ---")
    
    print(f"Vector store created and saved to {persist_directory}")
    return vectorstore

def main():
    """Main ingestion pipeline"""
    print("=== RAG Document Ingestion Pipeline ===\n")
    
    # Define paths
    docs_path = "docs"
    persistent_directory = "db/chroma_db"
    
    # Step 1: Load documents
    documents = load_documents(docs_path)  

    # Step 2: Split into chunks
    chunks = split_documents(documents)

    if os.path.exists(persistent_directory):
        print(f"\nRemoving existing vector store at {persistent_directory}...")
        shutil.rmtree(persistent_directory)
    
    # # Step 3: Create vector store
    vectorstore = create_vector_store(chunks, persistent_directory)
    
    print("\n Ingestion complete! Your documents are now ready for RAG queries.")
    return vectorstore

if __name__ == "__main__":
    main()




# documents = [
#    Document(
#        page_content="Google LLC is an American multinational corporation and technology company focusing on online advertising, search engine technology, cloud computing, computer software, quantum computing, e-commerce, consumer electronics, and artificial intelligence (AI).",
#        metadata={'source': 'docs/google.txt'}
#    ),
#    Document(
#        page_content="Microsoft Corporation is an American multinational corporation and technology conglomerate headquartered in Redmond, Washington.",
#        metadata={'source': 'docs/microsoft.txt'}
#    ),
#    Document(
#        page_content="Nvidia Corporation is an American technology company headquartered in Santa Clara, California.",
#        metadata={'source': 'docs/nvidia.txt'}
#    ),
#    Document(
#        page_content="Space Exploration Technologies Corp., commonly referred to as SpaceX, is an American space technology company headquartered at the Starbase development site in Starbase, Texas.",
#        metadata={'source': 'docs/spacex.txt'}
#    ),
#    Document(
#        page_content="Tesla, Inc. is an American multinational automotive and clean energy company headquartered in Austin, Texas.",
#        metadata={'source': 'docs/tesla.txt'}
#    )
# ]

