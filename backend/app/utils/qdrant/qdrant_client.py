from qdrant_client import QdrantClient
from qdrant_client.http import models

import os

# Config for Qdrant (could be moved to env variables)
QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
COLLECTION_NAME = "rag_documents"
VECTOR_SIZE = 384  # For all-MiniLM-L6-v2

client = QdrantClient(url=QDRANT_URL)

def ensure_collection_exists():
    """Ensure the Qdrant collection exists before inserting documents."""
    try:
        collections_response = client.get_collections()
        collection_names = [col.name for col in collections_response.collections]
        
        if COLLECTION_NAME not in collection_names:
            print(f"Creating Qdrant collection: {COLLECTION_NAME}")
            client.create_collection(
                collection_name=COLLECTION_NAME,
                vectors_config=models.VectorParams(
                    size=VECTOR_SIZE,
                    distance=models.Distance.COSINE
                )
            )
            print("Collection created successfully.")
    except Exception as e:
        print(f"Error checking/creating Qdrant collection: {e}")

def get_qdrant_client():
    return client
