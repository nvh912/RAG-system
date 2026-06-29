from fastapi import APIRouter, Response, Depends
from sqlalchemy.orm import Session
from backend.app.schemas.auth_schema import (
    RegisterRequest,
    LoginRequest,
)
from backend.app.database.connection import (
    SessionLocal,
)
from backend.app.models.user import User
from backend.app.utils.auth.security import hash_password, verify_password
from backend.app.utils.auth.jwt import create_access_token, verify_token
from backend.app.dependencies import get_current_user

router = APIRouter()

@router.post("/register")
def register(
    data: RegisterRequest
):
    try:
        db: Session = SessionLocal()

        existing_user = (
            db.query(User)
            .filter(
                User.email == data.email
            )
            .first()
        )

        if existing_user:
            return {
                "error": "Email already exists"
            } 

        user = User(
            name=data.name,
            email=data.email,
            password=hash_password(data.password),
        )
        db.add(user)
        db.commit()

        return {
            "message": "Register success"
        }
    finally:
        db.close()

@router.post("/login")
def login(
    data: LoginRequest,
    response: Response,
):
    db: Session = SessionLocal()

    try:
        user = (
            db.query(User)
            .filter(
                User.email == data.email
            )
            .first()
        )

        if not user:
            return {
                "error": "User not found"
            }

        if (not verify_password(data.password, user.password)):
            return {
                "error": "Wrong password"
            }
        
        token = create_access_token(
            {
                "user_id": user.id,
                "user_email": user.email,
            }
        )

        response.set_cookie(
            key="token",
            value=token,
            httponly=True,
            max_age=60 * 60 * 24, # 24 hours
            samesite="lax",
        )

        return {
            "message": "Login successful",
            "token": token,
            "user": {
                "name": user.name,
                "email": user.email,
            }
        }
    
    finally:
        db.close()

@router.post("/chat")
def chat(user = Depends(get_current_user)):
    return {"message": "Protected", "user": user}

@router.post("/logout")
def logout(response: Response):
    response.delete_cookie("token")
    return {"message": "Logged out"}

@router.get("/me")
def me(user = Depends(get_current_user)):
    db = SessionLocal()
    try:
        db_user = db.query(User).filter(User.id == user["user_id"]).first()
        return {
            "user_id": db_user.id,
            "email": db_user.email,
            "username": db_user.name,
        }
    finally:
        db.close()