from typing import Any

from fastapi import APIRouter, Query, status

from app.api.deps import Db, User
from app.core.errors import AppError
from app.services import training_plans, wger

router = APIRouter(prefix="/training-plans", tags=["Plans d'entraînement"])


@router.get("", summary="Plans actifs de l'utilisateur")
async def list_plans(
    user: User,
    db: Db,
    ensure: bool = Query(False, description="Génère un premier plan si l'utilisateur n'en a aucun"),
) -> list[dict[str, Any]]:
    if ensure:
        try:
            return await training_plans.get_or_create_active_plans(db, user.id)
        except wger.WgerUnavailableError as exc:
            raise AppError("Le catalogue Wger est temporairement indisponible.", 503) from exc
    return await training_plans.list_active_plans(db, user.id)


@router.post("", status_code=status.HTTP_201_CREATED, summary="Générer un nouveau plan (archive le plan actif)")
async def create_plan(user: User, db: Db) -> dict[str, Any]:
    try:
        return await training_plans.create_plan(db, user.id)
    except wger.WgerUnavailableError as exc:
        raise AppError("Le catalogue Wger est temporairement indisponible.", 503) from exc


@router.get("/{plan_id}")
async def get_plan(plan_id: str, user: User, db: Db) -> dict[str, Any]:
    return await training_plans.get_plan(db, user.id, plan_id)
