from typing import Any

import httpx
import respx

from app.utils.dates import today_iso
from tests.conftest import create_user, login

WGER = "https://wger.test/api/v2"


def meal(**overrides: Any) -> dict[str, Any]:
    return {
        "meal": "midi",
        "foodName": "Riz",
        "quantity": 150,
        "calories": 195,
        "protein": 4,
        "carbs": 42,
        "fat": 0.5,
        **overrides,
    }


async def test_meals_and_water(client: httpx.AsyncClient, auth_headers: dict, db: Any) -> None:
    created = await client.post("/nutrition/meals", headers=auth_headers, json=meal())
    assert created.status_code == 201
    await client.post("/nutrition/meals", headers=auth_headers, json=meal(meal="soir", date="2026-01-02"))
    await client.put("/nutrition/water", headers=auth_headers, json={"amount": 1500})

    today = (await client.get("/nutrition", headers=auth_headers)).json()
    assert [m["foodName"] for m in today["meals"]] == ["Riz"] and today["water"] == 1500
    assert today["meals"][0]["date"] == today_iso() and today["meals"][0]["sourceName"] == "Wger"
    other_day = (await client.get("/nutrition?date=2026-01-02", headers=auth_headers)).json()
    assert len(other_day["meals"]) == 1 and other_day["water"] == 0

    meal_id = created.json()["id"]
    assert (await client.delete(f"/nutrition/meals/{meal_id}", headers=auth_headers)).status_code == 200
    assert (await client.delete(f"/nutrition/meals/{meal_id}", headers=auth_headers)).status_code == 404
    assert (await client.delete("/nutrition/meals/not-an-id", headers=auth_headers)).status_code == 404


async def test_cannot_delete_someone_elses_meal(client: httpx.AsyncClient, auth_headers: dict, db: Any) -> None:
    meal_id = (await client.post("/nutrition/meals", headers=auth_headers, json=meal())).json()["id"]
    await create_user(db, "eve@example.com")
    eve = await login(client, "eve@example.com")
    assert (await client.delete(f"/nutrition/meals/{meal_id}", headers=eve)).status_code == 404
    assert await db.mealEntries.count_documents({}) == 1


async def test_meal_validation(client: httpx.AsyncClient, auth_headers: dict, db: Any) -> None:
    for overrides in ({"quantity": 0}, {"calories": -5}, {"meal": "brunch"}, {"foodName": ""}):
        response = await client.post("/nutrition/meals", headers=auth_headers, json=meal(**overrides))
        assert response.status_code == 422, overrides
    assert (await client.put("/nutrition/water", headers=auth_headers, json={"amount": -1})).status_code == 422


@respx.mock
async def test_food_search_and_cache_fallback(client: httpx.AsyncClient, auth_headers: dict, db: Any) -> None:
    route = respx.get(f"{WGER}/ingredientinfo/").mock(
        return_value=httpx.Response(
            200,
            json={
                "count": 1,
                "results": [
                    {
                        "id": 7,
                        "uuid": "u7",
                        "name": "Banane",
                        "energy": 89.4,
                        "protein": "1.1",
                        "carbohydrates": "22.8",
                        "fat": "0.3",
                        "weight_units": [],
                    }
                ],
            },
        )
    )
    short = (await client.get("/nutrition/foods?search=b", headers=auth_headers)).json()
    assert short["foods"] == [] and not route.called

    found = (await client.get("/nutrition/foods?search=banane", headers=auth_headers)).json()
    assert found["foods"][0]["id"] == "wger-food-7" and found["foods"][0]["calories"] == 89
    assert route.calls.last.request.url.params["name__search"] == "banane"
    assert await db.wgerFoods.count_documents({}) == 1

    route.mock(return_value=httpx.Response(502))
    fallback = await client.get("/nutrition/foods?search=bana", headers=auth_headers)
    assert fallback.status_code == 200 and fallback.json()["source"] == "wger-cache"
    nothing = await client.get("/nutrition/foods?search=pomme", headers=auth_headers)
    assert nothing.status_code == 503
