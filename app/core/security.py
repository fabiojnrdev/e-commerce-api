import secrets
from datetime import datetime, timedelta, timezone
from hashlib import sha256

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings

_pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")


def hash_password(plain_password: str) -> str:
    return _pwd_context.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return _pwd_context.verify(plain_password, hashed_password)


def create_access_token(user_id: str, role: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {"sub": user_id, "role": role, "exp": expire, "type": "access"}
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    """Levanta jose.JWTError se o token for inválido ou expirado."""
    return jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])


def generate_refresh_token() -> str:
    # 64 bytes de entropia -- alta o suficiente para não precisar de hash
    # lento (argon2) na verificação. Ver hash_refresh_token abaixo.
    return secrets.token_urlsafe(64)


def hash_refresh_token(raw_token: str) -> str:
    # SHA256, não argon2: o refresh token já tem entropia alta (gerado por
    # secrets.token_urlsafe), então força-bruta não é uma ameaça real aqui.
    # SHA256 é determinístico -- permite buscar no banco por hash direto
    # (WHERE token_hash = ?), o que argon2 (salt aleatório) não permite.
    return sha256(raw_token.encode()).hexdigest()


__all__ = [
    "JWTError",
    "hash_password",
    "verify_password",
    "create_access_token",
    "decode_access_token",
    "generate_refresh_token",
    "hash_refresh_token",
]
