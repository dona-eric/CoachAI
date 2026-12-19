"""Index MongoDB créés au démarrage (idempotent)."""

import logging

from pymongo import ASCENDING, DESCENDING, IndexModel
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import OperationFailure

logger = logging.getLogger(__name__)

INDEXES: dict[str, list[IndexModel]] = {
    "users": [IndexModel([("email", ASCENDING)], unique=True)],
    "accounts": [IndexModel([("provider", ASCENDING), ("providerAccountId", ASCENDING)], unique=True)],
    "userProfiles": [IndexModel([("userId", ASCENDING)], unique=True)],
    "verificationTokens": [IndexModel([("identifier", ASCENDING), ("token", ASCENDING)])],
    "passwordResetTokens": [IndexModel([("userId", ASCENDING)])],
    "trainingPlans": [
        IndexModel([("userId", ASCENDING), ("status", ASCENDING), ("updatedAt", DESCENDING)]),
        IndexModel([("userId", ASCENDING), ("id", ASCENDING)]),
    ],
    "workoutSessions": [IndexModel([("userId", ASCENDING), ("date", DESCENDING)])],
    "personalRecords": [IndexModel([("userId", ASCENDING), ("exerciseSlug", ASCENDING)])],
    "mealEntries": [IndexModel([("userId", ASCENDING), ("date", ASCENDING), ("createdAt", ASCENDING)])],
    "waterLogs": [IndexModel([("userId", ASCENDING), ("date", ASCENDING)])],
    "weightLogs": [IndexModel([("userId", ASCENDING), ("date", ASCENDING)])],
    "wgerExercises": [IndexModel([("sourceId", ASCENDING)], unique=True), IndexModel([("slug", ASCENDING)])],
    "wgerVideos": [IndexModel([("uuid", ASCENDING)], unique=True)],
    "wgerExerciseComments": [IndexModel([("uuid", ASCENDING)], unique=True)],
    "wgerExerciseTranslations": [IndexModel([("uuid", ASCENDING)], unique=True)],
    "wgerExerciseImages": [IndexModel([("uuid", ASCENDING)], unique=True)],
    "wgerExerciseAliases": [IndexModel([("uuid", ASCENDING)], unique=True)],
    "wgerTrophies": [IndexModel([("id", ASCENDING)], unique=True)],
    "wgerMuscles": [IndexModel([("id", ASCENDING)], unique=True)],
    "wgerEquipment": [IndexModel([("id", ASCENDING)], unique=True)],
    "wgerCategories": [IndexModel([("id", ASCENDING)], unique=True)],
    "wgerFoods": [IndexModel([("id", ASCENDING)], unique=True)],
}


async def ensure_indexes(db: AsyncDatabase) -> None:
    for collection, indexes in INDEXES.items():
        try:
            await db[collection].create_indexes(indexes)
        except OperationFailure as exc:
            # Une base existante peut contenir des doublons ou un index de même clé aux options
            # différentes : on journalise sans empêcher l'API de démarrer.
            logger.warning("Index non créé sur %s : %s", collection, exc)
