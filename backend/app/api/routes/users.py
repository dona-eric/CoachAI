from typing import Any

from fastapi import APIRouter, status

from app.api.deps import Db, User
from app.schemas.auth import UserOut
from app.schemas.common import Message
from app.schemas.users import ProfileOut, ProfileUpdate, WeightLogCreate
from app.services import profiles
from app.services.auth import user_out

router = APIRouter(prefix="/users/me", tags=["Utilisateur"])


@router.get("", response_model=UserOut, summary="Compte de l'utilisateur connecté")
async def me(user: User) -> UserOut:
    return user_out(user.document)


@router.get("/profile", response_model=ProfileOut, response_model_exclude_none=True)
async def get_profile(user: User, db: Db) -> dict[str, Any]:
    return await profiles.get_profile(db, user)


@router.patch("/profile", response_model=Message, summary="Mise à jour du profil (onboarding et page profil)")
async def update_profile(payload: ProfileUpdate, user: User, db: Db) -> Message:
    await profiles.update_profile(db, user, payload)
    return Message(message="Profil mis à jour.")


@router.get("/records", summary="Records personnels")
async def personal_records(user: User, db: Db) -> list[dict[str, Any]]:
    return await profiles.list_personal_records(db, user.id)


@router.get("/trophies", summary="Trophées Wger et progression de l'utilisateur")
async def trophies(user: User, db: Db) -> list[dict[str, Any]]:
    return await profiles.trophy_progress(db, user.id)


@router.get("/weight-logs", summary="Historique du poids")
async def weight_logs(user: User, db: Db) -> list[dict[str, Any]]:
    return await profiles.list_weight_logs(db, user.id)


@router.post("/weight-logs", status_code=status.HTTP_201_CREATED, summary="Enregistrer un poids")
async def add_weight_log(payload: WeightLogCreate, user: User, db: Db) -> dict[str, Any]:
    return await profiles.add_weight_log(db, user.id, payload)
