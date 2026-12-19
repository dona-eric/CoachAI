from pydantic import BaseModel, Field, field_validator

from app.schemas.common import Meal
from app.utils.dates import parse_iso_date


class MealCreate(BaseModel):
    date: str | None = Field(default=None, description="YYYY-MM-DD, aujourd'hui (UTC) par défaut")
    meal: Meal
    ingredientId: str | None = None
    ingredientUuid: str | None = None
    sourceName: str = "Wger"
    brand: str | None = None
    weightUnit: str | None = None
    foodName: str = Field(min_length=1)
    emoji: str = "🍽️"
    quantity: float = Field(gt=0, description="Grammes")
    calories: float = Field(ge=0)
    protein: float = Field(default=0, ge=0)
    carbs: float = Field(default=0, ge=0)
    fat: float = Field(default=0, ge=0)

    @field_validator("date")
    @classmethod
    def _date(cls, value: str | None) -> str | None:
        if value is not None and parse_iso_date(value) is None:
            raise ValueError("Date invalide.")
        return value


class WaterUpdate(BaseModel):
    amount: float = Field(ge=0, description="Total d'eau bu aujourd'hui, en ml")


class Created(BaseModel):
    id: str
