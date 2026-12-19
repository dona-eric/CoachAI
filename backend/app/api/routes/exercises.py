import asyncio
import logging
import re
from typing import Any

from fastapi import APIRouter, Depends, Response

from app.api.deps import Db, require_internal_secret
from app.core.errors import AppError
from app.services import wger
from app.services.wger_sync import sync_wger_catalog
from app.utils.dates import utcnow
from app.utils.mongo import serialize

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/exercises", tags=["Exercices"])

WGER_DOWN = "Le catalogue Wger est temporairement indisponible."
_catalog_lock = asyncio.Lock()


@router.get("", summary="Catalogue d'exercices (cache MongoDB, rempli depuis Wger si vide)")
async def list_exercises(db: Db) -> dict[str, Any]:
    async with _catalog_lock:  # évite plusieurs remplissages simultanés du cache
        try:
            exercises = await wger.load_exercise_catalog(db)
        except wger.WgerUnavailableError as exc:
            logger.error("Catalogue Wger indisponible : %s", exc)
            raise AppError(WGER_DOWN, 503) from exc
    return {"source": "wger-cache", "exercises": exercises}


@router.get("/featured", summary="Exercice de démonstration (page d'accueil)")
async def featured(response: Response) -> dict[str, Any]:
    try:
        exercise = await wger.fetch_featured_exercise()
    except wger.WgerUnavailableError as exc:
        logger.error("Exercice de démonstration indisponible : %s", exc)
        raise AppError("Démonstration temporairement indisponible.", 503) from exc
    if exercise is None:
        raise AppError("Aucun exercice illustré disponible.", 404)
    response.headers["Cache-Control"] = "public, max-age=3600, stale-while-revalidate=86400"
    return {"exercise": exercise}


@router.get("/metadata", summary="Muscles, équipements et catégories Wger")
async def metadata(db: Db) -> dict[str, Any]:
    try:
        return await wger.get_catalog_metadata(db)
    except wger.WgerUnavailableError as exc:
        raise AppError("Les métadonnées Wger sont temporairement indisponibles.", 503) from exc


@router.post(
    "/sync",
    dependencies=[Depends(require_internal_secret)],
    summary="Synchronisation complète du catalogue Wger (réservé à l'administration, plusieurs minutes)",
)
async def sync(db: Db) -> dict[str, Any]:
    try:
        summary = await sync_wger_catalog(db)
    except wger.WgerUnavailableError as exc:
        logger.error("Synchronisation Wger échouée : %s", exc)
        raise AppError("La synchronisation complète Wger a échoué.", 503) from exc
    return {"source": "wger", "syncedAt": utcnow().isoformat(), "summary": summary}


@router.get("/{slug}", summary="Détail d'un exercice (slug terminé par l'identifiant Wger)")
async def get_exercise(slug: str, db: Db) -> dict[str, Any]:
    match = re.search(r"-(\d+)$", slug)
    if not match:
        raise AppError("Exercice introuvable.", 404)
    source_id = int(match.group(1))
    cached = await db.wgerExercises.find_one({"sourceId": source_id}, wger.DETAIL_PROJECTION)
    if cached:
        return serialize(cached)
    try:
        exercise = await wger.fetch_exercise_by_source_id(source_id)
    except wger.WgerUnavailableError as exc:
        raise AppError(WGER_DOWN, 503) from exc
    if exercise is None:
        raise AppError("Exercice introuvable.", 404)
    return {key: value for key, value in exercise.items() if key not in wger.RAW_RECORD_FIELDS}
