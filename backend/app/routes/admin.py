from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.app.database.connection import SessionLocal
from backend.app.models.user import User
from backend.app.models.document import Document
from backend.app.dependencies import get_admin_user
from backend.app.utils.minio.minio_client import delete_file, get_presigned_url
from pydantic import BaseModel

router = APIRouter()

class RoleUpdateRequest(BaseModel):
    role: str

@router.get("/users")
def get_users(admin_user = Depends(get_admin_user)):
    db = SessionLocal()
    try:
        users = db.query(User).all()
        result = []
        for u in users:
            docs = db.query(Document).filter(Document.user_id == u.id).all()
            result.append({
                "id": u.id,
                "name": u.name,
                "email": u.email,
                "role": u.role,
                "documents": [
                    {
                        "id": d.id,
                        "name": d.filename,
                        "uploadDate": d.created_at.isoformat(),
                        "url": get_presigned_url(d.minio_key),
                        "status": d.status,
                    }
                    for d in docs
                ]
            })
        return result
    finally:
        db.close()

@router.put("/users/{user_id}/role")
def update_user_role(user_id: int, request: RoleUpdateRequest, admin_user = Depends(get_admin_user)):
    if request.role not in ["admin", "user"]:
        raise HTTPException(400, "Invalid role")
    
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(404, "User not found")
        
        user.role = request.role
        db.commit()
        return {"message": f"User role updated to {request.role}"}
    finally:
        db.close()

@router.delete("/users/{user_id}")
def delete_user(user_id: int, admin_user = Depends(get_admin_user)):
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(404, "User not found")
            
        # Delete user's documents from MinIO
        docs = db.query(Document).filter(Document.user_id == user_id).all()
        for doc in docs:
            delete_file(doc.minio_key)
            db.delete(doc)
            
        # Delete user
        db.delete(user)
        db.commit()
        return {"message": "User and associated documents deleted"}
    finally:
        db.close()

@router.delete("/documents/{doc_id}")
def delete_document_admin(doc_id: int, admin_user = Depends(get_admin_user)):
    db = SessionLocal()
    try:
        doc = db.query(Document).filter(Document.id == doc_id).first()
        if not doc:
            raise HTTPException(404, "Document not found")
            
        delete_file(doc.minio_key)
        db.delete(doc)
        db.commit()
        return {"message": "Document deleted"}
    finally:
        db.close()
