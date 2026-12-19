"""Inscription, vérification d'email, mots de passe, connexion et synchronisation OAuth.

Les documents écrits gardent la forme utilisée par l'application Next.js (et l'adaptateur
MongoDB d'Auth.js) pour que les comptes existants restent utilisables.
"""

import logging
from datetime import timedelta
from typing import Any

from fastapi import status
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError

from app.core.errors import AppError
from app.core.security import create_token, hash_password, random_token, sha256_hex, verify_password
from app.schemas.auth import (
    LoginRequest,
    OAuthSyncRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserOut,
    VerifyEmailRequest,
)
from app.services import mail
from app.services.profiles import create_default_profile
from app.utils.dates import utcnow
from app.utils.mongo import parse_object_id

logger = logging.getLogger(__name__)

VERIFICATION_TTL = timedelta(hours=24)
RESET_TTL = timedelta(hours=1)

RESEND_MESSAGE = "Si ce compte existe et n'est pas vérifié, un nouvel email a été envoyé."
FORGOT_MESSAGE = "Si ce compte existe, un lien de réinitialisation a été envoyé."
INVALID_CREDENTIALS = "Identifiants incorrects."


def user_out(user: dict[str, Any]) -> UserOut:
    return UserOut(
        id=str(user["_id"]),
        name=user.get("name") or "",
        email=user.get("email") or "",
        image=user.get("image"),
        emailVerified=user.get("emailVerified"),
        createdAt=user.get("createdAt"),
    )


def issue_tokens(user: dict[str, Any]) -> TokenResponse:
    user_id = str(user["_id"])
    access_token, expires_in = create_token(user_id, "access")
    refresh_token, _ = create_token(user_id, "refresh")
    return TokenResponse(
        access_token=access_token, refresh_token=refresh_token, expires_in=expires_in, user=user_out(user)
    )


async def _create_verification_token(db: AsyncDatabase, email: str) -> str:
    token = random_token()
    await db.verificationTokens.delete_many({"identifier": email})
    await db.verificationTokens.insert_one(
        {"identifier": email, "token": token, "expires": utcnow() + VERIFICATION_TTL}
    )
    return token


async def register(db: AsyncDatabase, payload: RegisterRequest) -> str:
    if await db.users.find_one({"email": payload.email}, {"_id": 1}):
        raise AppError("Cet email est déjà utilisé.", status.HTTP_409_CONFLICT)

    now = utcnow()
    try:
        result = await db.users.insert_one(
            {
                "name": payload.name,
                "email": payload.email,
                "passwordHash": hash_password(payload.password),
                "emailVerified": None,
                "image": None,
                "createdAt": now,
            }
        )
    except DuplicateKeyError as exc:
        raise AppError("Cet email est déjà utilisé.", status.HTTP_409_CONFLICT) from exc

    user_id = str(result.inserted_id)
    await create_default_profile(db, user_id)
    token = await _create_verification_token(db, payload.email)
    try:
        await mail.send_verification_email(payload.email, token)
    except mail.EmailDeliveryError:
        # Le compte existe déjà : l'utilisateur pourra redemander un email de vérification.
        logger.warning("Compte %s créé mais email de vérification non envoyé.", user_id)
    return user_id


async def verify_email(db: AsyncDatabase, payload: VerifyEmailRequest) -> None:
    verification = await db.verificationTokens.find_one({"identifier": payload.email, "token": payload.token})
    if verification is None:
        raise AppError("Lien de vérification invalide ou introuvable.")
    if verification["expires"] < utcnow():
        raise AppError("Ce lien de vérification a expiré.")

    result = await db.users.update_one({"email": payload.email}, {"$set": {"emailVerified": utcnow()}})
    if result.matched_count == 0:
        raise AppError("Utilisateur introuvable.", status.HTTP_404_NOT_FOUND)
    await db.verificationTokens.delete_one({"_id": verification["_id"]})


async def resend_verification(db: AsyncDatabase, email: str) -> None:
    if not email:
        return
    user = await db.users.find_one({"email": email})
    if user is None or user.get("emailVerified"):
        return
    token = await _create_verification_token(db, email)
    await mail.send_verification_email(email, token)


async def forgot_password(db: AsyncDatabase, email: str) -> None:
    if not email:
        return
    user = await db.users.find_one({"email": email})
    if user is None:
        return
    token = random_token()
    user_id = str(user["_id"])
    await db.passwordResetTokens.delete_many({"userId": user_id})
    await db.passwordResetTokens.insert_one(
        {"userId": user_id, "tokenHash": sha256_hex(token), "expires": utcnow() + RESET_TTL, "createdAt": utcnow()}
    )
    await mail.send_password_reset_email(email, token)


async def reset_password(db: AsyncDatabase, payload: ResetPasswordRequest) -> None:
    user = await db.users.find_one({"email": payload.email})
    reset = user and await db.passwordResetTokens.find_one(
        {"userId": str(user["_id"]), "tokenHash": sha256_hex(payload.token), "expires": {"$gt": utcnow()}}
    )
    if not reset:
        raise AppError("Lien invalide ou expiré.")
    await db.users.update_one({"_id": user["_id"]}, {"$set": {"passwordHash": hash_password(payload.password)}})
    await db.passwordResetTokens.delete_one({"_id": reset["_id"]})


async def login(db: AsyncDatabase, payload: LoginRequest) -> TokenResponse:
    user = await db.users.find_one({"email": payload.email})
    if user is None or not user.get("passwordHash"):
        raise AppError(INVALID_CREDENTIALS, status.HTTP_401_UNAUTHORIZED)
    if not verify_password(payload.password, user["passwordHash"]):
        raise AppError(INVALID_CREDENTIALS, status.HTTP_401_UNAUTHORIZED)
    if not user.get("emailVerified"):
        raise AppError("Veuillez vérifier votre email avant de vous connecter.", status.HTTP_403_FORBIDDEN)
    return issue_tokens(user)


async def refresh(db: AsyncDatabase, user_id: str | None) -> TokenResponse:
    object_id = parse_object_id(user_id) if user_id else None
    user = await db.users.find_one({"_id": object_id}) if object_id else None
    if user is None:
        raise AppError("Session expirée. Reconnectez-vous.", status.HTTP_401_UNAUTHORIZED)
    return issue_tokens(user)


async def sync_oauth_user(db: AsyncDatabase, payload: OAuthSyncRequest) -> TokenResponse:
    """Retrouve ou crée l'utilisateur lié à un compte Google/GitHub, puis émet ses jetons.

    Un compte existant (même email) n'est lié automatiquement que si le fournisseur a vérifié l'email,
    sinon n'importe qui pourrait prendre le contrôle d'un compte en créant un compte OAuth à son email.
    """
    account = await db.accounts.find_one({"provider": payload.provider, "providerAccountId": payload.providerAccountId})
    user = await db.users.find_one({"_id": account["userId"]}) if account else None

    if user is None:
        user = await db.users.find_one({"email": payload.email})
        if user is not None and not payload.emailVerified:
            raise AppError(
                "Un compte existe déjà avec cet email. Connectez-vous avec votre mot de passe.",
                status.HTTP_409_CONFLICT,
            )
        now = utcnow()
        if user is None:
            result = await db.users.insert_one(
                {
                    "name": (payload.name or payload.email.split("@")[0]).strip(),
                    "email": payload.email,
                    "image": payload.image,
                    "emailVerified": now if payload.emailVerified else None,
                    "createdAt": now,
                }
            )
            user = await db.users.find_one({"_id": result.inserted_id})
            await create_default_profile(db, str(result.inserted_id))
        elif not user.get("emailVerified"):
            await db.users.update_one({"_id": user["_id"]}, {"$set": {"emailVerified": now}})
            user["emailVerified"] = now

        await db.accounts.update_one(
            {"provider": payload.provider, "providerAccountId": payload.providerAccountId},
            {"$set": {"userId": user["_id"], "type": "oauth"}},
            upsert=True,
        )

    if not await db.userProfiles.find_one({"userId": str(user["_id"])}, {"_id": 1}):
        await create_default_profile(db, str(user["_id"]))
    return issue_tokens(user)
