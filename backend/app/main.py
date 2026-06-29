from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.app.routes import auth, chat, document, admin
from backend.app.database.connection import engine, Base
from backend.app.models.user import User

app = FastAPI()

# Create tables
Base.metadata.create_all(
    bind=engine
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=".*",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routes
app.include_router(
    auth.router,
    prefix="/auth",
    tags=["Auth"],
)

app.include_router(
    chat.router, 
    prefix="/chat", 
    tags=["Chat"], 
)

app.include_router(
    document.router,
    prefix="/document",
    tags=["Document"],
)

app.include_router(
    admin.router,
    prefix="/admin",
    tags=["Admin"],
)

@app.get("/")
def root():
    return {
        "message":
        "Backend running"
    }
