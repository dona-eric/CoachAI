"""Synchronisation complète du catalogue Wger vers MongoDB (port de lib/wger-sync.ts)."""

import asyncio
import logging
from typing import Any

from pymongo import ReplaceOne
from pymongo.asynchronous.database import AsyncDatabase

from app.db.indexes import ensure_indexes
from app.services import wger
from app.utils.dates import utcnow

logger = logging.getLogger(__name__)


def _unique_by(items: list[dict[str, Any]], key: str) -> list[dict[str, Any]]:
    return list({item[key]: item for item in items}.values())


async def _replace_by_key(db: AsyncDatabase, collection: str, documents: list[dict[str, Any]], key: str) -> None:
    if documents:
        await db[collection].bulk_write(
            [ReplaceOne({key: document[key]}, document, upsert=True) for document in documents], ordered=False
        )


async def sync_wger_catalog(db: AsyncDatabase) -> dict[str, int]:
    logger.info("Synchronisation Wger : début")
    metadata, exercises, trophies = await asyncio.gather(
        wger.fetch_catalog_metadata(), wger.fetch_exercises(), wger.fetch_trophies()
    )

    collected = {
        field: _unique_by([record for e in exercises for record in e[field]], "uuid")
        for field in ("videoRecords", "commentRecords", "translationRecords", "imageRecords", "wgerAliasRecords")
    }

    await ensure_indexes(db)
    await _replace_by_key(db, "wgerExercises", exercises, "sourceId")
    await _replace_by_key(db, "wgerVideos", collected["videoRecords"], "uuid")
    await _replace_by_key(db, "wgerExerciseComments", collected["commentRecords"], "uuid")
    await _replace_by_key(db, "wgerExerciseTranslations", collected["translationRecords"], "uuid")
    await _replace_by_key(db, "wgerExerciseImages", collected["imageRecords"], "uuid")
    await _replace_by_key(db, "wgerExerciseAliases", collected["wgerAliasRecords"], "uuid")
    await _replace_by_key(db, "wgerTrophies", trophies, "id")
    await _replace_by_key(db, "wgerMuscles", metadata["muscles"], "id")
    await _replace_by_key(db, "wgerEquipment", metadata["equipment"], "id")
    await _replace_by_key(db, "wgerCategories", metadata["categories"], "id")
    await db.wgerCatalogMetadata.replace_one(
        {"key": "catalog"}, {"key": "catalog", **metadata, "syncedAt": utcnow()}, upsert=True
    )

    summary = {
        "exercises": len(exercises),
        "videos": len(collected["videoRecords"]),
        "comments": len(collected["commentRecords"]),
        "translations": len(collected["translationRecords"]),
        "images": len(collected["imageRecords"]),
        "aliases": len(collected["wgerAliasRecords"]),
        "muscles": len(metadata["muscles"]),
        "equipment": len(metadata["equipment"]),
        "categories": len(metadata["categories"]),
        "trophies": len(trophies),
    }
    logger.info("Synchronisation Wger : terminée %s", summary)
    return summary
