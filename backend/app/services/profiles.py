"""Profils sportifs (`userProfiles`), poids et records personnels."""

from typing import Any

from pymongo import ASCENDING, DESCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.core.errors import AppError
from app.schemas.users import ProfileUpdate, WeightLogCreate
from app.services.trophies import calculate_trophy_progress
from app.utils.dates import today_iso, utcnow
from app.utils.mongo import serialize

PROFILE_FIELDS = ("age", "height", "weight", "level", "goal", "equipment", "activePlanId", "onboardingDone")


async def create_default_profile(db: AsyncDatabase, user_id: str) -> None:
    """Profil vide créé à l'inscription : l'onboarding le complète."""
    await db.userProfiles.update_one(
        {"userId": user_id},
        {
            "$setOnInsert": {
                "userId": user_id,
                "level": "debutant",
                "goal": "sante",
                "equipment": ["bodyweight"],
                "streak": 0,
                "onboardingDone": False,
                "updatedAt": utcnow(),
            }
        },
        upsert=True,
    )


async def get_profile(db: AsyncDatabase, user: Any) -> dict[str, Any]:
    profile = await db.userProfiles.find_one({"userId": user.id})
    if profile is None:
        raise AppError("Profil introuvable", 404)
    return {**serialize(profile), "name": user.name, "email": user.email}


async def update_profile(db: AsyncDatabase, user: Any, payload: ProfileUpdate) -> None:
    data = payload.model_dump(exclude_unset=True)
    if "name" in data and data["name"] is not None:
        await db.users.update_one({"_id": user.object_id}, {"$set": {"name": data["name"]}})

    update = {key: data[key] for key in PROFILE_FIELDS if key in data and data[key] is not None}
    update["updatedAt"] = utcnow()
    await db.userProfiles.update_one({"userId": user.id}, {"$set": update}, upsert=True)

    # Un poids saisi alimente aussi l'historique de poids (utilisé par les statistiques).
    if "weight" in update:
        await _upsert_weight(db, user.id, today_iso(), update["weight"])


async def _upsert_weight(db: AsyncDatabase, user_id: str, date: str, weight: float) -> None:
    await db.weightLogs.update_one(
        {"userId": user_id, "date": date},
        {"$set": {"weight": weight}, "$setOnInsert": {"userId": user_id, "date": date, "createdAt": utcnow()}},
        upsert=True,
    )


async def list_weight_logs(db: AsyncDatabase, user_id: str) -> list[dict[str, Any]]:
    cursor = db.weightLogs.find({"userId": user_id}).sort("date", ASCENDING)
    return serialize(await cursor.to_list())


async def add_weight_log(db: AsyncDatabase, user_id: str, payload: WeightLogCreate) -> dict[str, Any]:
    date = payload.date or today_iso()
    await _upsert_weight(db, user_id, date, payload.weight)
    await db.userProfiles.update_one(
        {"userId": user_id, "$or": [{"lastWeightDate": {"$lte": date}}, {"lastWeightDate": {"$exists": False}}]},
        {"$set": {"weight": payload.weight, "lastWeightDate": date, "updatedAt": utcnow()}},
    )
    return serialize(await db.weightLogs.find_one({"userId": user_id, "date": date}))


async def list_personal_records(db: AsyncDatabase, user_id: str) -> list[dict[str, Any]]:
    cursor = db.personalRecords.find({"userId": user_id}).sort("date", DESCENDING)
    return serialize(await cursor.to_list())


async def trophy_progress(db: AsyncDatabase, user_id: str) -> list[dict[str, Any]]:
    trophies = await db.wgerTrophies.find({}, {"_id": 0}).to_list()
    sessions = await db.workoutSessions.find(
        {"userId": user_id}, {"date": 1, "totalSets": 1, "exerciseResults": 1}
    ).to_list()
    return calculate_trophy_progress(trophies, sessions)
