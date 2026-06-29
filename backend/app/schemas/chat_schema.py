from pydantic import BaseModel

class MessageRequest(BaseModel):
    role: str
    content: str

class SessionRequest(BaseModel):
    title: str = "New Chat"