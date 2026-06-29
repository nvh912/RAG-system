from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from backend.app.database.connection import SessionLocal
from backend.app.models.chat import ChatSession, ChatMessage
from backend.app.dependencies import get_current_user
from fastapi.responses import StreamingResponse
from backend.app.schemas.chat_schema import MessageRequest, SessionRequest
from backend.app.utils.rag.generation import generate_rag_response_stream

router = APIRouter()

@router.get("/sessions")
def get_sessions(user = Depends(get_current_user)):
    db = SessionLocal()
    try:
        sessions = (
            db.query(ChatSession)
            .filter(ChatSession.user_id == user["user_id"])
            .order_by(ChatSession.created_at.desc())
            .all()
        )
        return [
            {
                "id": s.id,
                "title": s.title,
                "created_at": s.created_at,
            }
            for s in sessions
        ]
    finally:
        db.close()

@router.get("/sessions/{session_id}/messages")
def get_messages(
    session_id: int, 
    skip: int = 0, 
    limit: int = 20, 
    user = Depends(get_current_user)
):
    db = SessionLocal()
    try:
        session = (
            db.query(ChatSession)
            .filter(
                ChatSession.id == session_id,
                ChatSession.user_id == user["user_id"]
            )
            .first()
        )
        if not session:
            return {"error": "Session not found"}

        messages = (
            db.query(ChatMessage)
            .filter(ChatMessage.session_id == session_id)
            .order_by(ChatMessage.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )
        return [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "created_at": m.created_at,
            }
            for m in reversed(messages)
        ]
    finally:
        db.close()

@router.post("/sessions")
def create_session(body: SessionRequest, user = Depends(get_current_user)):
    db = SessionLocal()
    try:
        session = ChatSession(
            user_id=user["user_id"],
            title=body.title,
        )
        db.add(session)
        db.commit()
        db.refresh(session)
        return {"id": session.id, "title": session.title}
    finally:
        db.close()

@router.post("/sessions/{session_id}/messages")
def save_message(
    session_id: int,
    body: MessageRequest,       # nhận từ request body, không phải query params
    user = Depends(get_current_user)
):
    db = SessionLocal()
    try:
        # Kiểm tra session thuộc về user này
        session = (
            db.query(ChatSession)
            .filter(
                ChatSession.id == session_id,
                ChatSession.user_id == user["user_id"]
            )
            .first()
        )
        if not session:
            return {"error": "Session not found"}

        message = ChatMessage(
            session_id=session_id,
            role=body.role,
            content=body.content,
        )
        db.add(message)
        db.commit()
        db.refresh(message)
        return {
            "id": message.id,
            "role": message.role,
            "content": message.content,
        }
    finally:
        db.close()

class StreamRequest(BaseModel):
    question: str
    document_ids: list[int]

@router.post("/sessions/{session_id}/stream")
async def stream_message(
    session_id: int,
    body: StreamRequest,
    user = Depends(get_current_user)
):
    db = SessionLocal()
    try:
        # Verify session
        session = (
            db.query(ChatSession)
            .filter(
                ChatSession.id == session_id,
                ChatSession.user_id == user["user_id"]
            )
            .first()
        )
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        # Get chat history (limit 6)
        messages = (
            db.query(ChatMessage)
            .filter(ChatMessage.session_id == session_id)
            .order_by(ChatMessage.created_at.asc())
            .all()
        )

        return StreamingResponse(
            generate_rag_response_stream(body.question, body.document_ids, messages),
            media_type="text/plain"
        )
    finally:
        db.close()

@router.put("/{session_id}")
def rename_chat(
    session_id: int,
    data: dict,
    user = Depends(
        get_current_user
    )
):
    db = SessionLocal()

    try:
        session = (
            db.query(ChatSession)
            .filter(
                ChatSession.id == session_id,
                ChatSession.user_id == user["user_id"],
            )
            .first()
        )

        if not session:
            raise HTTPException(
                status_code=404,
                detail="Session not found"
            )

        session.title = data["title"]

        db.commit()

        return {
            "message":
                "Renamed successfully"
        }

    finally:
        db.close()

@router.delete("/{session_id}")
def delete_chat(
    session_id: int,
    user = Depends(
        get_current_user
    )
):
    db = SessionLocal()

    try:
        session = (
            db.query(ChatSession)
            .filter(
                ChatSession.id == session_id,
                ChatSession.user_id == user["user_id"],
            )
            .first()
        )

        if not session:
            raise HTTPException(
                status_code=404,
                detail="Session not found"
            )

        db.delete(session)

        db.commit()

        return {
            "message":
                "Deleted successfully"
        }

    finally:
        db.close()
