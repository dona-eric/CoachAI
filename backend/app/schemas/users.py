from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import Goal, Level, MongoModel
from app.utils.dates import parse_iso_date, today_iso


class ProfileUpdate(BaseModel):
    """Champs modifiables du profil (onboarding et page profil). Tous optionnels."""

    name: str | None = Field(default=None, min_length=2, max_length=80)
    age: int | None = Field(default=None, ge=13, le=100)
    height: float | None = Field(default=None, ge=100, le=250, description="Taille en cm")
    weight: float | None = Field(default=None, ge=25, le=400, description="Poids en kg")
    level: Level | None = None
    goal: Goal | None = None
    equipment: list[str] | None = None
    activePlanId: str | None = None
    onboardingDone: bool | None = None

    @field_validator("name", mode="before")
    @classmethod
    def _strip(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class ProfileOut(MongoModel):
    id: str = Field(alias="_id", serialization_alias="_id")
    userId: str
    name: str
    email: str
    age: int | None = None
    height: float | None = None
    weight: float | None = None
    level: Level
    goal: Goal
    equipment: list[str]
    activePlanId: str | None = None
    streak: int = 0
    weeklyStreak: int | None = None
    lastSessionDate: str | None = None
    onboardingDone: bool = False
    updatedAt: datetime | None = None


class WeightLogCreate(BaseModel):
    weight: float = Field(ge=25, le=400, description="Poids en kg")
    date: str | None = Field(default=None, description="YYYY-MM-DD, aujourd'hui par défaut")

    @field_validator("date")
    @classmethod
    def _date(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if parse_iso_date(value) is None or value > today_iso():
            raise ValueError("Date invalide.")
        return value
