from datetime import datetime, timedelta, timezone
from hashlib import sha256
from uuid import uuid4
from jose import jwt, JWTError
from passlib.context import CryptContext
from fastapi import HTTPException, status
from app.core.config import settings

pwd_context = CryptContext(schemes=['argon2'], deprecated='auto')
ALGORITHM = 'HS256'

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(password: str, password_hash: str) -> bool:
    return pwd_context.verify(password, password_hash)

def create_token(user_id: str, role: str, token_type: str, expires_delta: timedelta) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        'sub': user_id,
        'role': role,
        'type': token_type,
        'iat': now,
        'exp': now + expires_delta,
        'jti': str(uuid4()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=ALGORITHM)

def create_access_token(user_id: str, role: str) -> str:
    return create_token(user_id, role, 'access', timedelta(minutes=settings.jwt_access_expire_minutes))

def create_refresh_token(user_id: str, role: str) -> str:
    return create_token(user_id, role, 'refresh', timedelta(days=settings.jwt_refresh_expire_days))

def decode_token(token: str, expected_type: str = 'access') -> dict:
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[ALGORITHM])
    except JWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Invalid or expired token') from exc
    if payload.get('type') != expected_type or not payload.get('sub'):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Invalid token type')
    return payload

def hash_token(token: str) -> str:
    return sha256(token.encode('utf-8')).hexdigest()
