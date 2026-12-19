"""Journal alimentaire, hydratation et recherche d'aliments Wger."""

import logging
import re
from typing import Any

from pymongo import ASCENDING, ReplaceOne
from pymongo.asynchronous.database import AsyncDatabase

from app.core.errors import AppError
from app.schemas.nutrition import MealCreate
from app.services import wger
from app.utils.dates import today_iso, utcnow
from app.utils.mongo import parse_object_id, serialize

logger = logging.getLogger(__name__)


async def day_summary(db: AsyncDatabase, user_id: str, day: str | None) -> dict[str, Any]:
    day = day or today_iso()
    meals = await db.mealEntries.find({"userId": user_id, "date": day}).sort("createdAt", ASCENDING).to_list()
    water = await db.waterLogs.find_one({"userId": user_id, "date": day})
    return {"meals": serialize(meals), "water": (water or {}).get("amount") or 0}


async def add_meal(db: AsyncDatabase, user_id: str, payload: MealCreate) -> str:
    document = {**payload.model_dump(), "userId": user_id, "date": payload.date or today_iso(), "createdAt": utcnow()}
    result = await db.mealEntries.insert_one(document)
    return str(result.inserted_id)


async def delete_meal(db: AsyncDatabase, user_id: str, meal_id: str) -> None:
    object_id = parse_object_id(meal_id)
    result = await db.mealEntries.delete_one({"_id": object_id, "userId": user_id}) if object_id else None
    if result is None or result.deleted_count == 0:
        raise AppError("Repas introuvable.", 404)


async def set_water(db: AsyncDatabase, user_id: str, amount: float) -> float:
    await db.waterLogs.update_one(
        {"userId": user_id, "date": today_iso()}, {"$set": {"amount": amount, "updatedAt": utcnow()}}, upsert=True
    )
    return amount


async def search_foods(db: AsyncDatabase, search: str, page: int) -> tuple[dict[str, Any], int]:
    """Recherche Wger, mise en cache des résultats ; en cas de panne, repli sur le cache local."""
    search = search.strip()
    if len(search) < 2:
        return {"source": "wger", "foods": []}, 200
    try:
        foods = await wger.search_foods(search, page)
    except wger.WgerUnavailableError as exc:
        logger.error("Recherche d'aliments Wger impossible : %s", exc)
        cached = (
            await db.wgerFoods.find({"name": {"$regex": re.escape(search), "$options": "i"}}, {"_id": 0})
            .limit(20)
            .to_list()
        )
        return {"source": "wger-cache", "foods": cached}, 200 if cached else 503

    if foods:
        await db.wgerFoods.bulk_write([ReplaceOne({"id": f["id"]}, f, upsert=True) for f in foods], ordered=False)
    return {
        "source": "wger",
        "foods": [{k: v for k, v in f.items() if k != "_id"} for f in foods],
        "page": page,
        "pageSize": len(foods),
    }, 200
