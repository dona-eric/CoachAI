"""Point d'entrée de l'API CoachAI. Lancer : uv run uvicorn app.main:app --reload"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import setup_logging
from app.db import mongo
from app.db.indexes import ensure_indexes

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    setup_logging(settings.LOG_LEVEL)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        db = mongo.connect(settings)
        try:
            await ensure_indexes(db)
        except Exception as exc:  # l'API démarre même si la base est momentanément injoignable
            logger.error("Initialisation des index impossible : %s", exc)
        yield
        await mongo.close()

    app = FastAPI(
        title=settings.APP_NAME,
        version="2.0.0",
        description=(
            "API de CoachAI (KINETIC) : authentification, profils, exercices Wger, plans d'entraînement, "
            "séances, statistiques et nutrition. Le frontend Next.js ne passe que par cette API."
        ),
        lifespan=lifespan,
        docs_url=f"{settings.API_PREFIX}/docs",
        redoc_url=None,
        openapi_url=f"{settings.API_PREFIX}/openapi.json",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.API_PREFIX)
    return app


app = create_app()
