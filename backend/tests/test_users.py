from typing import Any

import httpx

from app.utils.dates import today_iso
from tests.conftest import create_user, login


async def test_get_and_update_profile(client: httpx.AsyncClient, db: Any) -> None:
    user_id = await create_user(db)
    headers = await login(client)

    profile = (await client.get("/users/me/profile", headers=headers)).json()
    assert profile["userId"] == user_id and profile["name"] == "Ada" and profile["email"] == "ada@example.com"
    assert profile["_id"] and profile["onboardingDone"] is False

    response = await client.patch(
        "/users/me/profile",
        headers=headers,
        json={
            "name": "  Ada Lovelace ",
            "age": 36,
            "height": 165,
            "weight": 58.5,
            "level": "intermediaire",
            "goal": "endurance",
            "equipment": ["bodyweight", "maison"],
            "onboardingDone": True,
            "streak": 999,  # champ non modifiable : ignoré
        },
    )
    assert response.status_code == 200, response.text

    profile = (await client.get("/users/me/profile", headers=headers)).json()
    assert profile["name"] == "Ada Lovelace"
    assert profile["goal"] == "endurance" and profile["onboardingDone"] is True and profile["streak"] == 0
    weights = (await client.get("/users/me/weight-logs", headers=headers)).json()
    assert [(w["date"], w["weight"]) for w in weights] == [(today_iso(), 58.5)]


async def test_profile_validation(client: httpx.AsyncClient, db: Any) -> None:
    await create_user(db)
    headers = await login(client)
    for body in ({"age": 12}, {"height": 90}, {"weight": 500}, {"name": "A"}, {"level": "expert"}):
        response = await client.patch("/users/me/profile", headers=headers, json=body)
        assert response.status_code == 422, body


async def test_weight_logs(client: httpx.AsyncClient, db: Any) -> None:
    user_id = await create_user(db)
    headers = await login(client)
    assert (
        await client.post("/users/me/weight-logs", headers=headers, json={"weight": 80, "date": "2026-01-01"})
    ).is_success
    assert (await client.post("/users/me/weight-logs", headers=headers, json={"weight": 78})).is_success
    # Une saisie plus ancienne ne remplace pas le poids actuel du profil.
    assert (
        await client.post("/users/me/weight-logs", headers=headers, json={"weight": 90, "date": "2025-06-01"})
    ).is_success
    future = await client.post("/users/me/weight-logs", headers=headers, json={"weight": 70, "date": "2999-01-01"})
    assert future.status_code == 422

    logs = (await client.get("/users/me/weight-logs", headers=headers)).json()
    assert [w["weight"] for w in logs] == [90, 80, 78]
    assert (await db.userProfiles.find_one({"userId": user_id}))["weight"] == 78


async def test_records_and_trophies(client: httpx.AsyncClient, db: Any) -> None:
    user_id = await create_user(db)
    headers = await login(client)
    await db.wgerTrophies.insert_many(
        [
            {
                "id": 1,
                "name": "Débutant",
                "description": "Terminer 1 séance",
                "trophy_type": "count",
                "order": 1,
                "is_hidden": False,
            },
            {"id": 2, "name": "Secret", "description": "Caché", "trophy_type": "count", "order": 2, "is_hidden": True},
        ]
    )
    await db.workoutSessions.insert_one({"userId": user_id, "date": "2026-01-05", "exerciseResults": []})
    await db.personalRecords.insert_one({"userId": user_id, "exerciseSlug": "wger-1", "date": "2026-01-05"})

    trophies = (await client.get("/users/me/trophies", headers=headers)).json()
    assert len(trophies) == 1 and trophies[0]["unlocked"] is True and trophies[0]["progress"] == 100
    records = (await client.get("/users/me/records", headers=headers)).json()
    assert records[0]["exerciseSlug"] == "wger-1"
