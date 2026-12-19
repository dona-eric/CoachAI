"""Dépendances FastAPI partagées : base de données, utilisateur courant, secret interne."""

import hmac
from typing import Annotated, Any

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import get_settings
from app.core.security import decode_token
from app.db.mongo import get_db
from app.utils.mongo import parse_object_id

Db = Annotated[AsyncDatabase, Depends(get_db)]

_bearer = HTTPBearer(auto_error=False, description="Jeton d'accès renvoyé par /auth/login")


class CurrentUser:
    """Utilisateur authentifié. `id` est la chaîne de l'ObjectId (format de `userProfiles.userId`)."""

    def __init__(self, document: dict[str, Any]) -> None:
        self.document = document
        self.id = str(document["_id"])
        self.object_id = document["_id"]
        self.name: str = document.get("name") or ""
        self.email: str = document.get("email") or ""


async def get_current_user(
    db: Db,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> CurrentUser:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Non authentifié",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized
    user_id = decode_token(credentials.credentials, "access")
    object_id = parse_object_id(user_id) if user_id else None
    if object_id is None:
        raise unauthorized
    user = await db.users.find_one({"_id": object_id})
    if user is None:
        raise unauthorized
    return CurrentUser(user)


User = Annotated[CurrentUser, Depends(get_current_user)]


async def require_internal_secret(
    x_internal_secret: Annotated[str | None, Header(description="Secret partagé avec le serveur Next.js")] = None,
) -> None:
    expected = get_settings().INTERNAL_API_SECRET
    if not x_internal_secret or not hmac.compare_digest(x_internal_secret, expected):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Accès refusé.")
