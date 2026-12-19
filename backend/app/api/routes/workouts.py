from typing import Any

from fastapi import APIRouter, Query, status

from app.api.deps import Db, User
from app.schemas.workouts import WorkoutCreate, WorkoutCreated
from app.services import workouts

router = APIRouter(prefix="/workouts", tags=["Séances"])


@router.get("", summary="Dernières séances")
async def list_workouts(user: User, db: Db, limit: int = Query(20, ge=1, le=500)) -> list[dict[str, Any]]:
    return await workouts.list_workouts(db, user.id, limit)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=WorkoutCreated,
    summary="Enregistrer une séance (records personnels et séries de jours mis à jour)",
)
async def create_workout(payload: WorkoutCreate, user: User, db: Db) -> WorkoutCreated:
    return await workouts.create_workout(db, user.id, payload)


@router.get("/stats", summary="Statistiques du tableau de bord")
async def stats(user: User, db: Db) -> dict[str, Any]:
    return await workouts.get_stats(db, user.id)


@router.get("/progress", summary="Progression par exercice")
async def progress(
    user: User, db: Db, exerciseId: str | None = Query(None, description="Limiter à un exercice")
) -> dict[str, Any]:
    return await workouts.get_progress(db, user.id, exerciseId.strip() if exerciseId else None)


@router.get("/performance", summary="Données de la page Performance")
async def performance(user: User, db: Db) -> dict[str, Any]:
    return await workouts.get_performance(db, user.id)
