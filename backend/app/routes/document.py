from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, BackgroundTasks
from backend.app.database.connection import SessionLocal
from backend.app.models.document import Document
from backend.app.utils.minio.minio_client import upload_file, get_presigned_url, delete_file
from backend.app.utils.rag.ingestion import process_document_background
from backend.app.dependencies import get_current_user

router = APIRouter()

@router.post("/upload")
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    user = Depends(get_current_user)
):
    minio_key = upload_file(file, user)

    db = SessionLocal()
    try:
        doc = Document(
            user_id=user["user_id"],
            filename=file.filename,
            minio_key=minio_key,
            status="uploaded",
        )
        db.add(doc)
        db.commit()
        db.refresh(doc)
        
        # Trigger background ingestion
        background_tasks.add_task(
            process_document_background,
            document_id=doc.id,
            minio_key=doc.minio_key,
            user_id=user["user_id"]
        )

        return {
            "message": "Upload successful",
            "id": doc.id,
            "filename": doc.filename,
            "minio_key": doc.minio_key,
            "url": get_presigned_url(doc.minio_key),
            "status": doc.status,
        }
    finally:
        db.close()

@router.get("")
def get_documents(user = Depends(get_current_user)):
    db = SessionLocal()
    try:
        docs = db.query(Document).filter(Document.user_id == user["user_id"]).all()
        return [
            {
                "id": d.id,
                "name": d.filename,
                "uploadDate": d.created_at.isoformat(),
                "url": get_presigned_url(d.minio_key),
                "status": d.status,
            }
            for d in docs
        ]
    finally:
        db.close()

@router.delete("/{document_id}")
def delete_document(document_id: int, user = Depends(get_current_user)):
    db = SessionLocal()
    try:
        doc = db.query(Document).filter(
            Document.id == document_id,
            Document.user_id == user["user_id"],
        ).first()

        if not doc:
            raise HTTPException(status_code=404, detail="Document not found")

        # Delete from MinIO
        delete_file(doc.minio_key)

        # Delete from Database
        db.delete(doc)
        db.commit()
        return {"message": "Document deleted"}
    finally:
        db.close()
    