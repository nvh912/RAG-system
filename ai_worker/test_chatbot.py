#!/usr/bin/env python
"""Quick chatbot test script"""
import os
from dotenv import load_dotenv

load_dotenv()

# Check API key
api_key = os.getenv("GOOGLE_API_KEY")
if not api_key:
    print("❌ Error: GOOGLE_API_KEY not found in .env")
    exit(1)

print("✅ API key found!")
print(f"   Key: {api_key[:20]}...")

# Check vector DB
if not os.path.exists("db/chroma_db"):
    print("\n⚠️  Vector DB not found. Need to run: python 1_ingestion_pipeline.py")
    exit(1)

print("✅ Vector DB found!")

# Try to import libraries
try:
    from langchain_chroma import Chroma
    from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
    from langchain_core.messages import HumanMessage, SystemMessage
    print("✅ All libraries imported successfully!")
except ImportError as e:
    print(f"❌ Import error: {e}")
    print("   Run: pip install -r requirements.txt")
    exit(1)

# Test embeddings
print("\n🔄 Testing embeddings...")
try:
    embeddings = GoogleGenerativeAIEmbeddings(model="models/embedding-001")
    test_embedding = embeddings.embed_query("test")
    print(f"✅ Embeddings working! (dimension: {len(test_embedding)})")
except Exception as e:
    print(f"❌ Embedding error: {e}")
    exit(1)

# Test LLM
print("\n🔄 Testing Gemini LLM...")
try:
    model = ChatGoogleGenerativeAI(model="gemini-1.5-flash")
    result = model.invoke([HumanMessage(content="Say 'Hello from Gemini!' in one sentence")])
    print(f"✅ Gemini working!")
    print(f"   Response: {result.content}")
except Exception as e:
    print(f"❌ LLM error: {e}")
    exit(1)

# Test retrieval
print("\n🔄 Testing retrieval...")
try:
    db = Chroma(
        persist_directory="db/chroma_db",
        embedding_function=embeddings,
    )
    retriever = db.as_retriever(search_kwargs={"k": 3})
    docs = retriever.invoke("What companies are in the database?")
    print(f"✅ Retrieval working! Found {len(docs)} documents")
    for i, doc in enumerate(docs, 1):
        preview = doc.page_content[:80]
        print(f"   Doc {i}: {preview}...")
except Exception as e:
    print(f"❌ Retrieval error: {e}")
    exit(1)

print("\n" + "="*50)
print("✅ ALL TESTS PASSED! Chatbot is ready to use.")
print("="*50)
print("\n🚀 Run this to start chatting:")
print("   python 4_history_aware_generation.py")
