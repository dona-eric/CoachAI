from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.utils.dates import parse_iso_date, today_iso

NonNegative = Field(default=None, ge=0)


class SetResult(BaseModel):
    setNumber: int = Field(gt=0)
    repsCompleted: float | None = NonNegative
    durationSeconds: float | None = NonNegative
    weightUsed: float | None = NonNegative
    restSeconds: float | None = NonNegative
    completed: bool
    skipped: bool | None = None
    difficulty: float | None = None
    notes: str | None = None


class ExerciseResult(BaseModel):
    exerciseId: str
    exerciseName: str
    setsCompleted: int = Field(default=0, ge=0)
    repsCompleted: float | None = NonNegative
    durationSeconds: float | None = NonNegative
    weightUsed: float | None = NonNegative
    plannedSets: int | None = None
    plannedReps: str | None = None
    sets: list[SetResult] = Field(default_factory=list)
    completed: bool | None = None


class WorkoutCreate(BaseModel):
    date: str = Field(description="YYYY-MM-DD (UTC), pas dans le futur")
    planId: str | None = None
    planName: str | None = None
    duration: float = Field(gt=0, le=600, description="Minutes")
    calories: float = Field(ge=0)
    exercisesDone: int = Field(default=0, ge=0)
    totalSets: int = Field(default=0, ge=0)
    mood: Literal[1, 2, 3, 4, 5] = 3
    notes: str = ""
    exerciseResults: list[ExerciseResult] = Field(default_factory=list)

    @field_validator("date")
    @classmethod
    def _date(cls, value: str) -> str:
        if parse_iso_date(value) is None or value > today_iso():
            raise ValueError("Données de séance incomplètes.")
        return value


class WorkoutCreated(BaseModel):
    id: str
    streak: int
    weeklyStreak: int
