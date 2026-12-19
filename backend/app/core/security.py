"""Hachage des mots de passe (compatible bcryptjs) et jetons JWT."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Literal

import bcrypt
import jwt

from app.core.config import get_settings

TokenType = Literal["access", "refresh"]

# bcrypt ne prend en compte que les 72 premiers octets ; bcryptjs (utilisé par Next.js) tronque
# silencieusement. On tronque de la même façon pour que les anciens comptes restent valides.
_BCRYPT_MAX_BYTES = 72
BCRYPT_ROUNDS = 12


def _password_bytes(password: str) -> bytes:
    return password.encode("utf-8")[:_BCRYPT_MAX_BYTES]


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_password_bytes(password), bcrypt.gensalt(BCRYPT_ROUNDS)).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(_password_bytes(password), password_hash.encode("ascii"))
    except ValueError:
        return False


def random_token() -> str:
    """Jeton opaque de 32 octets en hexadécimal (même format que l'application Next.js)."""
    return secrets.token_hex(32)


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def create_token(user_id: str, token_type: TokenType) -> tuple[str, int]:
    """Retourne (jeton, durée de validité en secondes)."""
    settings = get_settings()
    lifetime = (
        timedelta(minutes=settings.JWT_ACCESS_TTL_MINUTES)
        if token_type == "access"
        else timedelta(days=settings.JWT_REFRESH_TTL_DAYS)
    )
    now = datetime.now(UTC)
    payload = {
        "sub": user_id,
        "type": token_type,
        "iat": now,
        "exp": now + lifetime,
        "jti": secrets.token_hex(8),
    }
    token = jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
    return token, int(lifetime.total_seconds())


def decode_token(token: str, expected_type: TokenType) -> str | None:
    """Retourne l'identifiant utilisateur si le jeton est valide et du bon type, sinon None."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM],
            options={"require": ["sub", "exp", "type"]},
        )
    except jwt.PyJWTError:
        return None
    if payload.get("type") != expected_type:
        return None
    return str(payload["sub"])
