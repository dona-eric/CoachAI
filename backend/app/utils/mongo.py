"""Conversion des documents MongoDB en JSON."""

from typing import Any

from bson import ObjectId


def serialize(value: Any) -> Any:
    """Convertit récursivement les ObjectId en chaînes (les dates sont gérées par FastAPI)."""
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, dict):
        return {key: serialize(item) for key, item in value.items()}
    if isinstance(value, list):
        return [serialize(item) for item in value]
    return value


def parse_object_id(value: str) -> ObjectId | None:
    return ObjectId(value) if ObjectId.is_valid(value) else None
