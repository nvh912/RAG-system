from fastapi import Cookie, HTTPException, Depends
from backend.app.utils.auth.jwt import verify_token
from fastapi import HTTPException, Header

def get_current_user(authorization: str = Header(None)):
    if not authorization:
        raise HTTPException(401, "Not logged in")
    token = authorization.replace("Bearer ", "")
    return verify_token(token)

def get_admin_user(user = Depends(get_current_user)):
    from backend.app.database.connection import SessionLocal
    from backend.app.models.user import User
    
    db = SessionLocal()
    try:
        db_user = db.query(User).filter(User.id == user["user_id"]).first()
        if not db_user or db_user.role != "admin":
            raise HTTPException(403, "Not authorized. Admin role required.")
        return user
    finally:
        db.close()