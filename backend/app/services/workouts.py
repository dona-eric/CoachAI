"""Séances d'entraînement : enregistrement (records, séries de jours), statistiques et progression."""

from collections import Counter
from datetime import date, timedelta
from typing import Any

from pymongo import ASCENDING, DESCENDING
from pymongo.asynchronous.client_session import AsyncClientSession
from pymongo.asynchronous.database import AsyncDatabase

from app.db.mongo import get_client
from app.schemas.workouts import ExerciseResult, WorkoutCreate, WorkoutCreated
from app.utils.dates import parse_iso_date, today_iso, utcnow, week_start
from app.utils.mongo import serialize


def _completed_sets(result: dict[str, Any]) -> list[dict[str, Any]]:
    """Séries réellement faites ; sans détail des séries, une série synthétique est utilisée."""
    sets = result.get("sets") or []
    if sets:
        return [s for s in sets if s.get("completed") and not s.get("skipped")]
    return [
        {
            "setNumber": 1,
            "completed": True,
            "repsCompleted": result.get("repsCompleted"),
            "weightUsed": result.get("weightUsed"),
        }
    ]


def _normalize_result(result: ExerciseResult) -> dict[str, Any]:
    data = result.model_dump(exclude_none=True)
    if result.sets:
        data["setsCompleted"] = sum(1 for s in result.sets if s.completed and not s.skipped)
    return data


def _record_for(result: dict[str, Any]) -> tuple[float, str] | None:
    if not result.get("exerciseId") or not result.get("exerciseName") or result.get("setsCompleted", 0) <= 0:
        return None
    done = [s for s in result.get("sets", []) if s.get("completed") and not s.get("skipped")]
    max_weight = max((s.get("weightUsed") or 0 for s in done), default=0)
    max_reps = max((s.get("repsCompleted") or 0 for s in done), default=0)
    if max_weight > 0:
        return max_weight, "kg"
    if max_reps or result.get("repsCompleted"):
        return max_reps or result["repsCompleted"], "répétitions"
    return result["setsCompleted"], "séries"


async def _update_personal_records(
    db: AsyncDatabase, session: AsyncClientSession, user_id: str, workout_date: str, results: list[dict[str, Any]]
) -> None:
    now = utcnow()
    for result in results:
        record = _record_for(result)
        if record is None:
            continue
        value, unit = record
        query = {"userId": user_id, "exerciseSlug": result["exerciseId"]}
        existing = await db.personalRecords.find_one(query, session=session)
        if existing is None or value > (existing.get("numericValue") or 0):
            display = int(value) if float(value).is_integer() else value
            await db.personalRecords.update_one(
                query,
                {
                    "$set": {
                        **query,
                        "exerciseName": result["exerciseName"],
                        "emoji": "🏋️",
                        "value": f"{display} {unit}",
                        "numericValue": value,
                        "date": workout_date,
                        "createdAt": now,
                    }
                },
                upsert=True,
                session=session,
            )


def _daily_streak(profile: dict[str, Any] | None, today: date) -> int:
    last = parse_iso_date(str(profile.get("lastSessionDate") or "")) if profile else None
    if last is None:
        return 1
    gap = (today - last).days
    if gap == 1:
        return (profile.get("streak") or 0) + 1
    if gap == 0:
        return profile.get("streak") or 1
    return 1


def _weekly_streak(session_dates: list[str], today: date, target_per_week: int) -> int:
    """Nombre de semaines consécutives (en remontant depuis la semaine courante) où l'objectif est atteint."""
    counts = Counter(week_start(day) for value in session_dates if (day := parse_iso_date(value)))
    streak, cursor = 0, week_start(today)
    while counts.get(cursor, 0) >= target_per_week:
        streak += 1
        cursor -= timedelta(days=7)
    return streak


async def create_workout(db: AsyncDatabase, user_id: str, payload: WorkoutCreate) -> WorkoutCreated:
    results = [_normalize_result(result) for result in payload.exerciseResults]
    outcome: dict[str, Any] = {}

    async def transaction(session: AsyncClientSession) -> None:
        now = utcnow()
        inserted = await db.workoutSessions.insert_one(
            {
                "userId": user_id,
                "date": payload.date,
                "planId": payload.planId,
                "planName": payload.planName,
                "duration": payload.duration,
                "calories": payload.calories,
                "exercisesDone": payload.exercisesDone,
                "totalSets": payload.totalSets,
                "mood": payload.mood,
                "notes": payload.notes,
                "exerciseResults": results,
                "createdAt": now,
            },
            session=session,
        )
        await _update_personal_records(db, session, user_id, payload.date, results)

        today = date.fromisoformat(today_iso())
        profile = await db.userProfiles.find_one({"userId": user_id}, session=session)
        streak = _daily_streak(profile, today)

        plan_query: dict[str, Any] = {"userId": user_id}
        if profile and profile.get("activePlanId"):
            plan_query["id"] = profile["activePlanId"]
        else:
            plan_query["status"] = "active"
        plan = await db.trainingPlans.find_one(plan_query, {"sessionsPerWeek": 1}, session=session)
        target = max(1, int((plan or {}).get("sessionsPerWeek") or 3))
        dates = [d["date"] async for d in db.workoutSessions.find({"userId": user_id}, {"date": 1}, session=session)]
        weekly = _weekly_streak(dates, today, target)

        await db.userProfiles.update_one(
            {"userId": user_id},
            {
                "$set": {
                    "streak": streak,
                    "weeklyStreak": weekly,
                    "lastSessionDate": today.isoformat(),
                    "updatedAt": now,
                }
            },
            session=session,
        )
        outcome.update(id=str(inserted.inserted_id), streak=streak, weeklyStreak=weekly)

    async with get_client().start_session() as session:
        await session.with_transaction(transaction)
    return WorkoutCreated(**outcome)


async def list_workouts(db: AsyncDatabase, user_id: str, limit: int) -> list[dict[str, Any]]:
    cursor = db.workoutSessions.find({"userId": user_id}).sort("date", DESCENDING).limit(limit)
    return serialize(await cursor.to_list())


async def _active_plan(db: AsyncDatabase, user_id: str) -> dict[str, Any] | None:
    return await db.trainingPlans.find_one({"userId": user_id, "status": "active"}, sort=[("updatedAt", DESCENDING)])


def _muscle_progress(plan: dict[str, Any] | None) -> list[dict[str, Any]]:
    counts: Counter[str] = Counter(
        muscle
        for day in (plan or {}).get("weeklyPlan", [])
        for exercise in day.get("exercises", [])
        for muscle in exercise.get("muscles", [])
    )
    ranked = sorted(counts.items(), key=lambda item: item[1], reverse=True)[:8]
    return [{"name": name, "plannedExercises": count} for name, count in ranked]


def _weight_summary(weights: list[dict[str, Any]], profile: dict[str, Any] | None) -> float:
    values = [w["weight"] for w in weights if isinstance(w.get("weight"), int | float)]
    fallback = profile.get("weight") if profile and isinstance(profile.get("weight"), int | float) else None
    initial = values[0] if values else fallback
    current = values[-1] if values else fallback
    return current - initial if initial is not None and current is not None else 0


async def get_stats(db: AsyncDatabase, user_id: str) -> dict[str, Any]:
    sessions = await db.workoutSessions.find({"userId": user_id}).sort("date", DESCENDING).to_list()
    profile = await db.userProfiles.find_one({"userId": user_id})
    weights = await db.weightLogs.find({"userId": user_id}).sort("date", ASCENDING).to_list()
    plan = await _active_plan(db, user_id)
    today = date.fromisoformat(today_iso())
    monday = week_start(today).isoformat()

    total = len(sessions)
    week_sessions = [s for s in sessions if str(s.get("date", "")) >= monday]

    exercise_map: dict[str, dict[str, Any]] = {}
    for workout in reversed(sessions):  # ordre chronologique : « latest » = séance la plus récente
        for result in workout.get("exerciseResults") or []:
            stat = exercise_map.setdefault(
                result["exerciseId"],
                {
                    "id": result["exerciseId"],
                    "name": result.get("exerciseName"),
                    "sessions": 0,
                    "totalSets": 0,
                    "latestSets": 0,
                    "deltaSets": 0,
                    "muscles": [],
                },
            )
            done = (
                len([s for s in result.get("sets") or [] if s.get("completed") and not s.get("skipped")])
                if result.get("sets")
                else result.get("setsCompleted") or 0
            )
            stat["sessions"] += 1
            stat["totalSets"] += done
            stat["latestSets"] = done
            stat["deltaSets"] = (
                done - (stat["totalSets"] - done) / (stat["sessions"] - 1) if stat["sessions"] > 1 else 0
            )

    weekly_plan = (plan or {}).get("weeklyPlan") or []
    today_plan = weekly_plan[today.weekday()] if len(weekly_plan) > today.weekday() else None
    next_session = (
        next((day for day in weekly_plan if not day.get("isRest")), None)
        if today_plan and today_plan.get("isRest")
        else today_plan
    )
    water = await db.waterLogs.find_one({"userId": user_id, "date": today.isoformat()})

    return serialize(
        {
            "totalSessions": total,
            "totalCalories": sum(s.get("calories") or 0 for s in sessions),
            "avgDuration": round(sum(s.get("duration") or 0 for s in sessions) / total) if total else 0,
            "weekCalories": sum(s.get("calories") or 0 for s in week_sessions),
            "weekSessions": len(week_sessions),
            "streak": (profile or {}).get("streak") or 0,
            "weeklyStreak": (profile or {}).get("weeklyStreak") or 0,
            "recentSessions": sessions[:12],
            "weightHistory": weights,
            "weightDelta": _weight_summary(weights, profile),
            "muscleProgress": _muscle_progress(plan),
            "exerciseProgress": list(exercise_map.values())[:12],
            "nextSession": next_session,
            "waterToday": (water or {}).get("amount") or 0,
        }
    )


def _progress_points(sessions: list[dict[str, Any]], exercise_id: str) -> list[dict[str, Any]]:
    points = []
    for session in sessions:
        result = next((r for r in session.get("exerciseResults") or [] if r.get("exerciseId") == exercise_id), None)
        if result is None:
            continue
        done = _completed_sets(result)
        points.append(
            {
                "date": session.get("date") or "",
                "volume": sum((s.get("weightUsed") or 0) * (s.get("repsCompleted") or 0) for s in done),
                "sets": len(done),
                "reps": sum(s.get("repsCompleted") or 0 for s in done),
                "bestWeight": max((s.get("weightUsed") or 0 for s in done), default=0),
            }
        )
    return sorted(points, key=lambda point: point["date"])


async def get_progress(db: AsyncDatabase, user_id: str, exercise_id: str | None) -> dict[str, Any]:
    sessions = (
        await db.workoutSessions.find({"userId": user_id}, {"date": 1, "exerciseResults": 1})
        .sort("date", ASCENDING)
        .to_list()
    )
    all_results = [r for s in sessions for r in s.get("exerciseResults") or []]
    ids = [exercise_id] if exercise_id else list(dict.fromkeys(r["exerciseId"] for r in all_results))

    exercises = []
    for current_id in ids:
        points = _progress_points(sessions, current_id)
        name = next((r.get("exerciseName") for r in all_results if r.get("exerciseId") == current_id), current_id)
        exercises.append(
            {
                "exerciseId": current_id,
                "exerciseName": name,
                "sessions": len(points),
                "totalVolume": sum(p["volume"] for p in points),
                "bestWeight": max([0, *(p["bestWeight"] for p in points)]),
                "bestReps": max([0, *(p["reps"] for p in points)]),
                "volumeDelta": points[-1]["volume"] - points[0]["volume"] if points else 0,
                "points": points,
            }
        )
    return {"exercises": exercises}


async def get_performance(db: AsyncDatabase, user_id: str) -> dict[str, Any]:
    """Données de la page « Performance », calculées côté API (auparavant dans la page Next.js)."""
    sessions = await db.workoutSessions.find({"userId": user_id}).sort("date", DESCENDING).to_list()
    records = await db.personalRecords.find({"userId": user_id}).sort("date", DESCENDING).to_list()
    weights = await db.weightLogs.find({"userId": user_id}).sort("date", ASCENDING).to_list()
    plan = await _active_plan(db, user_id)
    total = len(sessions)

    exercise_map: dict[str, dict[str, Any]] = {}
    for workout in sessions:
        for result in workout.get("exerciseResults") or []:
            done = _completed_sets(result)
            volume = sum((s.get("weightUsed") or 0) * (s.get("repsCompleted") or 0) for s in done)
            stat = exercise_map.setdefault(
                result["exerciseId"],
                {
                    "id": result["exerciseId"],
                    "name": result.get("exerciseName"),
                    "sessions": 0,
                    "totalSets": 0,
                    "totalReps": 0,
                    "totalVolume": 0,
                    "bestWeight": 0,
                    "latestVolume": 0,
                    "previousVolume": 0,
                },
            )
            stat["previousVolume"] = stat["latestVolume"]
            stat["latestVolume"] = volume
            stat["sessions"] += 1
            stat["totalSets"] += len(done)
            stat["totalReps"] += sum(s.get("repsCompleted") or 0 for s in done)
            stat["totalVolume"] += volume
            stat["bestWeight"] = max([stat["bestWeight"], *(s.get("weightUsed") or 0 for s in done)])

    weight_values = [w for w in weights if isinstance(w.get("weight"), int | float)]
    return serialize(
        {
            "totalSessions": total,
            "totalCalories": sum(s.get("calories") or 0 for s in sessions),
            "avgDuration": round(sum(s.get("duration") or 0 for s in sessions) / total) if total else 0,
            "weightDelta": weight_values[-1]["weight"] - weight_values[0]["weight"] if len(weight_values) >= 2 else 0,
            "recentCalories": [{"date": s.get("date"), "calories": s.get("calories") or 0} for s in sessions[:7]],
            "exerciseProgress": sorted(
                exercise_map.values(), key=lambda e: (e["totalVolume"], e["sessions"]), reverse=True
            )[:12],
            "personalRecords": records,
            "weightHistory": [{"date": w.get("date"), "value": w["weight"]} for w in weight_values],
            "muscleProgress": _muscle_progress(plan),
        }
    )
