"""Génération de plans d'entraînement à partir du catalogue Wger (port de lib/training-plans.ts).

Génération par règles (pas d'IA) : filtrage par équipement, score selon l'objectif,
puis répartition sur la semaine.
"""

import uuid
from typing import Any

from pymongo import DESCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.core.errors import AppError
from app.services import wger
from app.utils.dates import utcnow
from app.utils.mongo import serialize

DAY_LABELS = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]
CARDIO_GOALS = ("endurance", "perte-de-poids")


def _matches_equipment(exercise: dict[str, Any], equipment: list[str]) -> bool:
    kind = exercise.get("equipment")
    if not equipment:
        return kind == "bodyweight"
    if "salle" in equipment and kind == "salle":
        return True
    if kind == "bodyweight":
        return True
    return kind in equipment


def _exercise_score(exercise: dict[str, Any], goal: str) -> int:
    category = exercise.get("category")
    if goal in CARDIO_GOALS:
        score = 4 if category == "cardio" else 2 if category == "core" else 0
    elif goal == "prise-de-masse":
        score = 4 if category == "force" else 0
    else:
        score = 3 if category == "mobilite" else 1
    return score + (1 if exercise.get("imageUrl") else 0) + (2 if exercise.get("videoUrls") else 0)


def _focus_for_goal(goal: str) -> list[str]:
    if goal in CARDIO_GOALS:
        return ["Cardio", "Full body", "Core"]
    if goal == "prise-de-masse":
        return ["Force haut du corps", "Force bas du corps", "Full body"]
    return ["Full body", "Mobilité", "Core"]


def generate_training_plan(user_id: str, profile: dict[str, Any], exercises: list[dict[str, Any]]) -> dict[str, Any]:
    goal = profile.get("goal", "sante")
    level = profile.get("level", "debutant")
    equipment = profile.get("equipment") or []

    # sorted() est stable, comme Array.prototype.sort : l'ordre d'origine départage les égalités.
    available = sorted(
        (e for e in exercises if _matches_equipment(e, equipment)),
        key=lambda e: _exercise_score(e, goal),
        reverse=True,
    )
    if len(available) < 6:
        raise AppError("Pas assez d'exercices Wger disponibles pour ce profil.", 503)

    sessions_per_week = 4 if goal in CARDIO_GOALS else 3
    focuses = _focus_for_goal(goal)

    # Priorité aux exercices qui ciblent au moins un muscle pas encore couvert.
    selected: list[dict[str, Any]] = []
    seen_muscles: set[str] = set()
    for exercise in available:
        muscles = exercise.get("muscles", [])
        if any(muscle not in seen_muscles for muscle in muscles):
            selected.append(exercise)
        seen_muscles.update(muscles)
    selected_ids = {id(e) for e in selected}
    ordered = selected + [e for e in available if id(e) not in selected_ids]

    training_days = [0, 1, 3, 5] if sessions_per_week == 4 else [0, 2, 4]
    weekly_plan = []
    for index, label in enumerate(DAY_LABELS):
        session_index = training_days.index(index) if index in training_days else -1
        is_rest = session_index == -1
        day_exercises = (
            []
            if is_rest
            else [
                {
                    "exerciseId": exercise["id"],
                    "exerciseName": exercise["name"],
                    "emoji": exercise.get("emoji", "🏋️"),
                    "sets": 2 if level == "debutant" else 3,
                    "reps": "30 sec" if goal == "endurance" else "10 reps",
                    "rest": 30 if goal == "endurance" else 60,
                    "muscles": exercise.get("muscles", []),
                    "equipment": exercise.get("equipmentNames", []),
                    "imageUrl": exercise.get("imageUrl"),
                    "videoUrls": exercise.get("videoUrls", []),
                    "sourceId": exercise.get("sourceId"),
                    "sourceUuid": exercise.get("uuid"),
                    "videoIds": [v["id"] for v in exercise.get("videos") or [] if v.get("id") is not None],
                }
                for exercise in ordered[session_index * 4 : session_index * 4 + 4]
            ]
        )
        day: dict[str, Any] = {"day": index + 1, "label": label, "isRest": is_rest, "exercises": day_exercises}
        if not is_rest:
            day["focus"] = focuses[session_index % len(focuses)]
        weekly_plan.append(day)

    now = utcnow()
    return {
        "id": str(uuid.uuid4()),
        "userId": user_id,
        "name": f"Plan {goal.replace('-', ' ')} Wger",
        "description": "Plan personnalisé construit à partir des exercices réels Wger et de votre profil.",
        "level": level,
        "equipment": equipment,
        "goal": goal,
        "duration": 8,
        "sessionsPerWeek": sessions_per_week,
        "weeklyPlan": weekly_plan,
        "source": "wger",
        "status": "active",
        "createdAt": now,
        "updatedAt": now,
    }


async def list_active_plans(db: AsyncDatabase, user_id: str) -> list[dict[str, Any]]:
    cursor = db.trainingPlans.find({"userId": user_id, "status": "active"}).sort("updatedAt", DESCENDING)
    return serialize(await cursor.to_list())


async def get_plan(db: AsyncDatabase, user_id: str, plan_id: str) -> dict[str, Any]:
    plan = await db.trainingPlans.find_one({"id": plan_id, "userId": user_id})
    if plan is None:
        raise AppError("Plan introuvable", 404)
    return serialize(plan)


async def create_plan(db: AsyncDatabase, user_id: str) -> dict[str, Any]:
    profile = await db.userProfiles.find_one({"userId": user_id})
    if not profile or not profile.get("onboardingDone"):
        raise AppError("Complétez votre profil avant de générer un plan.")

    exercises = await wger.load_exercise_catalog(db)
    plan = generate_training_plan(user_id, profile, exercises)

    await db.trainingPlans.update_many(
        {"userId": user_id, "status": "active"}, {"$set": {"status": "archived", "updatedAt": utcnow()}}
    )
    await db.trainingPlans.insert_one(plan)
    await db.userProfiles.update_one({"userId": user_id}, {"$set": {"activePlanId": plan["id"], "updatedAt": utcnow()}})
    return serialize(plan)


async def get_or_create_active_plans(db: AsyncDatabase, user_id: str) -> list[dict[str, Any]]:
    """Comportement de la page « Entraînement » : génère un premier plan si l'utilisateur n'en a aucun."""
    plans = await list_active_plans(db, user_id)
    return plans or [await create_plan(db, user_id)]
