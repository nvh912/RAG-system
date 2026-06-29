# app/schemas/document_schema.py
from pydantic import BaseModel

class DocumentResponse(BaseModel):
    id: int
    filename: str
    minio_key: str
    status: str