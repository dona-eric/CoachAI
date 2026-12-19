import logging

from fastapi import APIRouter, Depends, status

from app.api.deps import Db, require_internal_secret
from app.core.errors import AppError
from app.core.security import decode_token
from app.schemas.auth import (
    EmailRequest,
    LoginRequest,
    OAuthSyncRequest,
    RefreshRequest,
    RegisterRequest,
    RegisterResponse,
    ResetPasswordRequest,
    TokenResponse,
    VerifyEmailRequest,
)
from app.schemas.common import Message
from app.services import auth as auth_service
from app.services.mail import EmailDeliveryError

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["Authentification"])


@router.post("/register", status_code=status.HTTP_201_CREATED, response_model=RegisterResponse)
async def register(payload: RegisterRequest, db: Db) -> RegisterResponse:
    user_id = await auth_service.register(db, payload)
    return RegisterResponse(message="Compte créé avec succès. Vérifiez votre email.", userId=user_id)


@router.post("/verify-email", response_model=Message)
async def verify_email(payload: VerifyEmailRequest, db: Db) -> Message:
    await auth_service.verify_email(db, payload)
    return Message(message="Email vérifié avec succès.")


@router.post("/resend-verification", response_model=Message)
async def resend_verification(payload: EmailRequest, db: Db) -> Message:
    try:
        await auth_service.resend_verification(db, payload.email)
    except EmailDeliveryError:
        logger.warning("Renvoi de l'email de vérification impossible.")
    # Réponse identique dans tous les cas : ne révèle pas si le compte existe.
    return Message(message=auth_service.RESEND_MESSAGE)


@router.post("/forgot-password", response_model=Message)
async def forgot_password(payload: EmailRequest, db: Db) -> Message:
    try:
        await auth_service.forgot_password(db, payload.email)
    except EmailDeliveryError:
        logger.warning("Envoi de l'email de réinitialisation impossible.")
    return Message(message=auth_service.FORGOT_MESSAGE)


@router.post("/reset-password", response_model=Message)
async def reset_password(payload: ResetPasswordRequest, db: Db) -> Message:
    await auth_service.reset_password(db, payload)
    return Message(message="Mot de passe réinitialisé.")


@router.post("/login", response_model=TokenResponse, summary="Connexion par email et mot de passe")
async def login(payload: LoginRequest, db: Db) -> TokenResponse:
    return await auth_service.login(db, payload)


@router.post("/refresh", response_model=TokenResponse, summary="Nouveaux jetons à partir du jeton de rafraîchissement")
async def refresh(payload: RefreshRequest, db: Db) -> TokenResponse:
    user_id = decode_token(payload.refresh_token, "refresh")
    if user_id is None:
        raise AppError("Session expirée. Reconnectez-vous.", status.HTTP_401_UNAUTHORIZED)
    return await auth_service.refresh(db, user_id)


@router.post(
    "/oauth",
    response_model=TokenResponse,
    dependencies=[Depends(require_internal_secret)],
    summary="Synchronisation d'une connexion Google/GitHub (réservé au serveur Next.js)",
)
async def oauth_sync(payload: OAuthSyncRequest, db: Db) -> TokenResponse:
    return await auth_service.sync_oauth_user(db, payload)
