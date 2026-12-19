"""Format d'erreur unique : {"error": "<message>"} (format déjà attendu par le frontend)."""

import logging
from collections.abc import Sequence
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Erreur métier renvoyée telle quelle au client."""

    def __init__(self, message: str, status_code: int = status.HTTP_400_BAD_REQUEST) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _validation_message(errors: Sequence[Any]) -> str:
    """Message lisible : celui d'un validateur métier s'il existe, sinon un message générique."""
    for err in errors:
        if err.get("loc", ())[-1:] == ("email",):
            return "Email invalide."
        context_error = err.get("ctx", {}).get("error")
        if err.get("type") == "value_error" and isinstance(context_error, ValueError):
            return str(context_error)
    return "Données invalides."


def _error(message: str, status_code: int, **extra: object) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"error": message, **extra})


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        return _error(exc.message, exc.status_code)

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        message = exc.detail if isinstance(exc.detail, str) else "Erreur."
        return JSONResponse(
            status_code=exc.status_code, content={"error": message}, headers=getattr(exc, "headers", None)
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        errors = exc.errors()
        fields = [{"field": ".".join(str(part) for part in err["loc"][1:]), "message": err["msg"]} for err in errors]
        return _error(_validation_message(errors), 422, fields=fields)

    @app.exception_handler(ServerSelectionTimeoutError)
    @app.exception_handler(ConnectionFailure)
    async def _database_unavailable(_: Request, exc: Exception) -> JSONResponse:
        logger.error("Base de données indisponible : %s", exc)
        return _error(
            "La base de données est momentanément indisponible. Réessayez dans quelques instants.",
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )
