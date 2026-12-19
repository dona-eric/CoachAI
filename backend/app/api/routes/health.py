import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pymongo.errors import PyMongoError

from app.api.deps import Db
from app.utils.dates import utcnow

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Santé"])


@router.get("/health", summary="État de l'API et de la base de données")
async def health(db: Db) -> JSONResponse:
    checked_at = utcnow().isoformat()
    try:
        await db.command({"ping": 1})
    except PyMongoError as exc:
        logger.error("Contrôle de santé : base indisponible (%s)", exc)
        return JSONResponse(
            status_code=503,
            content={"status": "degraded", "services": {"database": "unavailable"}, "checkedAt": checked_at},
        )
    return JSONResponse(content={"status": "ok", "services": {"database": "ok"}, "checkedAt": checked_at})
