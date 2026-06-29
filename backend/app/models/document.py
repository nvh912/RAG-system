from sqlalchemy import Column, Integer, String, ForeignKey, DateTime
from datetime import datetime, timezone
from backend.app.database.base import Base

class Document(Base):
    __tablename__ = "documents"

    id         = Column(Integer, primary_key=True, index=True)
    user_id    = Column(Integer, ForeignKey("users.id"), nullable=False)
    filename   = Column(String, nullable=False)
    minio_key  = Column(String, nullable=False)
    status     = Column(String, default="uploaded")  # uploaded | processing | indexed | failed
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))