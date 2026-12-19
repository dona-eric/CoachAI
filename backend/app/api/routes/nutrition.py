from typing import Any

from fastapi import APIRouter, Query, status
from fastapi.responses import JSONResponse

from app.api.deps import Db, User
from app.schemas.common import Message
from app.schemas.nutrition import Created, MealCreate, WaterUpdate
from app.services import nutrition

router = APIRouter(prefix="/nutrition", tags=["Nutrition"])


@router.get("", summary="Repas et eau d'une journée")
async def day(
    user: User, db: Db, date: str | None = Query(None, description="YYYY-MM-DD, aujourd'hui par défaut")
) -> dict[str, Any]:
    return await nutrition.day_summary(db, user.id, date)


@router.post("/meals", status_code=status.HTTP_201_CREATED, response_model=Created)
async def add_meal(payload: MealCreate, user: User, db: Db) -> Created:
    return Created(id=await nutrition.add_meal(db, user.id, payload))


@router.delete("/meals/{meal_id}", response_model=Message)
async def delete_meal(meal_id: str, user: User, db: Db) -> Message:
    await nutrition.delete_meal(db, user.id, meal_id)
    return Message(message="Supprimé.")


@router.put("/water", summary="Quantité d'eau bue aujourd'hui (total, en ml)")
async def set_water(payload: WaterUpdate, user: User, db: Db) -> dict[str, float]:
    return {"amount": await nutrition.set_water(db, user.id, payload.amount)}


@router.get("/foods", summary="Recherche d'aliments Wger")
async def foods(
    user: User, db: Db, search: str = Query("", max_length=100), page: int = Query(1, ge=1, le=50)
) -> JSONResponse:
    body, status_code = await nutrition.search_foods(db, search, page)
    return JSONResponse(content=body, status_code=status_code)
