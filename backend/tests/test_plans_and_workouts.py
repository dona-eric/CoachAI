from datetime import date, timedelta
from typing import Any

import httpx

from app.services.trophies import calculate_trophy_progress
from app.services.workouts import _weekly_streak
from app.utils.dates import today_iso
from tests.conftest import create_user, fake_exercise, login


async def seed_catalog(db: Any) -> None:
    await db.wgerExercises.insert_many(
        [fake_exercise(i, category="cardio" if i % 2 else "core") for i in range(1, 21)]
        + [fake_exercise(100, equipment="salle")]
    )


async def test_plan_requires_onboarding(client: httpx.AsyncClient, db: Any) -> None:
    await create_user(db, onboarded=False)
    headers = await login(client)
    response = await client.post("/training-plans", headers=headers)
    assert response.status_code == 400
    assert response.json()["error"] == "Complétez votre profil avant de générer un plan."


async def test_generate_list_and_get_plans(client: httpx.AsyncClient, auth_headers: dict, db: Any) -> None:
    await seed_catalog(db)
    await db.userProfiles.update_one({}, {"$set": {"goal": "perte-de-poids", "level": "debutant"}})

    first = await client.post("/training-plans", headers=auth_headers)
    assert first.status_code == 201, first.text
    plan = first.json()
    assert plan["sessionsPerWeek"] == 4 and len(plan["weeklyPlan"]) == 7
    training_days = [day for day in plan["weeklyPlan"] if not day["isRest"]]
    assert [day["label"] for day in training_days] == ["Lundi", "Mardi", "Jeudi", "Samedi"]
    assert all(ex["sets"] == 2 for day in training_days for ex in day["exercises"])
    # Les exercices de salle sont exclus pour un profil « bodyweight ».
    assert all(ex["exerciseId"] != "wger-100" for day in training_days for ex in day["exercises"])
    assert "translationRecords" not in str(plan)

    second = (await client.post("/training-plans", headers=auth_headers)).json()
    active = (await client.get("/training-plans", headers=auth_headers)).json()
    assert [p["id"] for p in active] == [second["id"]]
    assert (await db.trainingPlans.find_one({"id": plan["id"]}))["status"] == "archived"
    assert (await db.userProfiles.find_one({}))["activePlanId"] == second["id"]

    detail = await client.get(f"/training-plans/{plan['id']}", headers=auth_headers)
    assert detail.status_code == 200
    assert (await client.get("/training-plans/unknown", headers=auth_headers)).status_code == 404


async def test_ensure_creates_first_plan(client: httpx.AsyncClient, auth_headers: dict, db: Any) -> None:
    await seed_catalog(db)
    plans = (await client.get("/training-plans?ensure=true", headers=auth_headers)).json()
    assert len(plans) == 1
    again = (await client.get("/training-plans?ensure=true", headers=auth_headers)).json()
    assert again[0]["id"] == plans[0]["id"]


def workout_payload(**overrides: Any) -> dict[str, Any]:
    payload = {
        "date": today_iso(),
        "planId": "plan-1",
        "planName": "Plan test",
        "duration": 45,
        "calories": 320,
        "exercisesDone": 2,
        "totalSets": 5,
        "mood": 4,
        "exerciseResults": [
            {
                "exerciseId": "wger-1",
                "exerciseName": "Squat",
                "sets": [
                    {"setNumber": 1, "repsCompleted": 10, "weightUsed": 40, "completed": True},
                    {"setNumber": 2, "repsCompleted": 8, "weightUsed": 45, "completed": True},
                    {"setNumber": 3, "completed": False, "skipped": True},
                ],
            },
            {
                "exerciseId": "wger-2",
                "exerciseName": "Pompes",
                "sets": [{"setNumber": 1, "repsCompleted": 15, "completed": True}],
            },
        ],
    }
    return {**payload, **overrides}


async def test_create_workout_updates_records_and_streaks(
    client: httpx.AsyncClient, auth_headers: dict, db: Any
) -> None:
    response = await client.post("/workouts", headers=auth_headers, json=workout_payload())
    assert response.status_code == 201, response.text
    assert response.json()["streak"] == 1

    session = await db.workoutSessions.find_one({})
    squat = session["exerciseResults"][0]
    assert squat["setsCompleted"] == 2  # la série sautée n'est pas comptée

    records = {r["exerciseSlug"]: r for r in await db.personalRecords.find({}).to_list()}
    assert records["wger-1"]["value"] == "45 kg"
    assert records["wger-2"]["value"] == "15 répétitions"

    # Seconde séance le même jour, moins lourde : la série reste à 1 et le record est conservé.
    lighter = workout_payload()
    lighter["exerciseResults"][0]["sets"] = [{"setNumber": 1, "repsCompleted": 5, "weightUsed": 20, "completed": True}]
    second = await client.post("/workouts", headers=auth_headers, json=lighter)
    assert second.json()["streak"] == 1
    assert (await db.personalRecords.find_one({"exerciseSlug": "wger-1"}))["numericValue"] == 45

    profile = await db.userProfiles.find_one({})
    assert profile["lastSessionDate"] == today_iso()


async def test_daily_streak_continues_from_yesterday(client: httpx.AsyncClient, auth_headers: dict, db: Any) -> None:
    yesterday = (date.fromisoformat(today_iso()) - timedelta(days=1)).isoformat()
    await db.userProfiles.update_one({}, {"$set": {"lastSessionDate": yesterday, "streak": 4}})
    response = await client.post("/workouts", headers=auth_headers, json=workout_payload())
    assert response.json()["streak"] == 5


async def test_workout_validation(client: httpx.AsyncClient, auth_headers: dict, db: Any) -> None:
    for overrides in (
        {"date": "2999-01-01"},
        {"date": "05/01/2026"},
        {"duration": 0},
        {"duration": 601},
        {"calories": -1},
    ):
        response = await client.post("/workouts", headers=auth_headers, json=workout_payload(**overrides))
        assert response.status_code == 422, overrides
    assert await db.workoutSessions.count_documents({}) == 0


async def test_stats_progress_and_performance(client: httpx.AsyncClient, auth_headers: dict, db: Any) -> None:
    await seed_catalog(db)
    await client.post("/training-plans", headers=auth_headers)
    await client.post("/workouts", headers=auth_headers, json=workout_payload(date="2026-01-05"))
    await client.post("/workouts", headers=auth_headers, json=workout_payload())
    await client.put("/nutrition/water", headers=auth_headers, json={"amount": 750})

    stats = (await client.get("/workouts/stats", headers=auth_headers)).json()
    assert stats["totalSessions"] == 2 and stats["totalCalories"] == 640 and stats["avgDuration"] == 45
    assert stats["weekSessions"] >= 1 and stats["waterToday"] == 750
    assert stats["recentSessions"][0]["date"] == today_iso()
    squat = next(e for e in stats["exerciseProgress"] if e["id"] == "wger-1")
    assert squat["sessions"] == 2 and squat["totalSets"] == 4 and squat["latestSets"] == 2
    assert stats["muscleProgress"] and stats["nextSession"] is not None

    progress = (await client.get("/workouts/progress?exerciseId=wger-1", headers=auth_headers)).json()
    points = progress["exercises"][0]["points"]
    assert [p["date"] for p in points] == ["2026-01-05", today_iso()]
    assert points[0]["volume"] == 10 * 40 + 8 * 45 and points[0]["bestWeight"] == 45

    performance = (await client.get("/workouts/performance", headers=auth_headers)).json()
    assert performance["totalSessions"] == 2
    assert performance["exerciseProgress"][0]["id"] == "wger-1"
    assert len(performance["personalRecords"]) == 2

    listed = (await client.get("/workouts?limit=1", headers=auth_headers)).json()
    assert len(listed) == 1


def test_weekly_streak_counts_consecutive_complete_weeks() -> None:
    today = date(2026, 3, 18)  # mercredi
    dates = ["2026-03-16", "2026-03-17", "2026-03-09", "2026-03-11", "2026-03-02"]
    assert _weekly_streak(dates, today, target_per_week=2) == 2
    assert _weekly_streak(dates, today, target_per_week=1) == 3
    assert _weekly_streak([], today, target_per_week=1) == 0


def test_trophy_progress_rules() -> None:
    trophies = [
        {"id": 1, "name": "Régulier", "description": "3 jours d'affilée", "trophy_type": "sequence", "order": 2},
        {"id": 2, "name": "Guerrier du week-end", "description": "2 week-ends", "trophy_type": "sequence", "order": 3},
        {"id": 3, "name": "Costaud", "description": "Soulever 1 000 kg", "trophy_type": "volume", "order": 1},
    ]
    sessions = [
        {
            "date": "2026-03-07",
            "exerciseResults": [{"sets": [{"completed": True, "weightUsed": 50, "repsCompleted": 10}]}],
        },
        {"date": "2026-03-08", "exerciseResults": [{"weightUsed": 20, "repsCompleted": 10}]},
        {"date": "2026-03-09"},
        {"date": "2026-03-14"},
        {"date": "2026-03-15"},
    ]
    progress = {t["id"]: t for t in calculate_trophy_progress(trophies, sessions)}
    assert [t["id"] for t in calculate_trophy_progress(trophies, sessions)] == [3, 1, 2]
    assert progress[1]["current"] == 3 and progress[1]["unlocked"]
    assert progress[2]["current"] == 2 and progress[2]["unlocked"]
    assert progress[3]["target"] == 1000 and progress[3]["current"] == 700 and progress[3]["progress"] == 70
