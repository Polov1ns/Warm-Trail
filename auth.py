import hashlib
import hmac
import os
import secrets
from itsdangerous import URLSafeSerializer, BadSignature
from fastapi import Request, Depends
from sqlalchemy.orm import Session
from database import get_db
from models import User

_EPHEMERAL_SESSION_SECRET = secrets.token_urlsafe(32)


def _session_serializer() -> URLSafeSerializer:
    secret = os.getenv("SESSION_SECRET") or _EPHEMERAL_SESSION_SECRET
    return URLSafeSerializer(secret, salt="session-cookie")


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    pwd_hash = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()
    return f"{salt}${pwd_hash}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, pwd_hash = stored_hash.split("$", 1)
    except ValueError:
        return False
    check = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()
    return hmac.compare_digest(pwd_hash, check)


def create_session_token(user_id: int) -> str:
    return _session_serializer().dumps({"user_id": user_id})


def decode_session_token(token: str) -> int | None:
    try:
        data = _session_serializer().loads(token)
        return data.get("user_id")
    except BadSignature:
        return None


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    token = request.cookies.get("session_token")
    if not token:
        return None
    user_id = decode_session_token(token)
    if not user_id:
        return None
    return db.query(User).filter(User.id == user_id).first()