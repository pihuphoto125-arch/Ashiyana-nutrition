from passlib.context import CryptContext
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from fastapi import Request
from typing import Optional
import os

SECRET = os.environ.get("APP_SECRET", "dev-secret-change-me")
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
serializer = URLSafeTimedSerializer(SECRET)

def hash_password(p: str) -> str:
    return pwd_context.hash(p)

def verify_password(p: str, h: str) -> bool:
    return pwd_context.verify(p, h)

def set_session_cookie(response, user_id: int):
    token = serializer.dumps({"uid": user_id})
    response.set_cookie("session", token, httponly=True, samesite="lax")
    return token

def get_current_user_id(request: Request) -> Optional[int]:
    token = request.cookies.get("session")
    if not token:
        return None
    try:
        data = serializer.loads(token, max_age=60*60*24*7)  # 7 days
        return data.get("uid")
    except (BadSignature, SignatureExpired):
        return None
