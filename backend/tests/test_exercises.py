from typing import Any

import httpx
import respx

from app.services import wger
from app.services.wger import normalize_exercise, slugify
from tests.conftest import INTERNAL_HEADERS, fake_exercise

WGER = "https://wger.test/api/v2"

EXERCISE_INFO = {
    "id": 91,
    "uuid": "ex-91",
    "category": {"id": 8, "name": "Arms"},
    "muscles": [{"id": 1, "name": "Biceps brachii", "name_en": "Biceps"}],
    "muscles_secondary": [{"id": 2, "name": "Brachialis", "name_en": ""}],
    "equipment": [{"id": 3, "name": "Dumbbell"}],
    "translations": [
        {
            "id": 500,
            "uuid": "t-en",
            "name": "Biceps curl",
            "exercise": 91,
            "description": "<p>Curl  the bar</p>",
            "language": 2,
        },
        {
            "id": 501,
            "uuid": "t-fr",
            "name": "Curl biceps à l'haltère",
            "exercise": 91,
            "description": "<p>Fléchir  les <b>coudes</b></p>",
            "language": 12,
        },
    ],
    "images": [
        {"image": "https://img.test/1.png", "is_main": False},
        {"image": "https://img.test/2.png", "is_main": True},
    ],
    "videos": [
        {"id": 1, "uuid": "v1", "exercise": 91, "video": "https://vid.test/1.mp4", "duration": "12.5"},
        {"id": 1, "uuid": "v1", "exercise": 91, "video": "https://vid.test/1.mp4", "duration": "12.5"},
    ],
    "aliases": [{"alias": "Curl"}],
    "comments": [{"comment": "Garder le dos droit"}],
}


def test_slugify_matches_frontend() -> None:
    assert slugify("Curl biceps à l'haltère") == "curl-biceps-a-l-haltere"
    assert slugify("  --Développé  couché!! ") == "developpe-couche"


def test_normalize_exercise() -> None:
    exercise = normalize_exercise(
        EXERCISE_INFO,
        comments=[{"id": 9, "uuid": "c9", "translation": 501, "comment": "Top"}, {"id": 10, "translation": 999}],
    )
    assert exercise is not None
    assert exercise["name"] == "Curl biceps à l'haltère"  # traduction française prioritaire
    assert exercise["slug"] == "curl-biceps-a-l-haltere-91"
    assert exercise["description"] == "Fléchir les coudes"
    assert exercise["equipment"] == "salle" and exercise["category"] == "force"
    assert exercise["muscles"] == ["Biceps", ""]  # name_en vide conservé comme dans la version TypeScript
    assert exercise["imageUrl"] == "https://img.test/2.png"
    assert exercise["videoUrls"] == ["https://vid.test/1.mp4"]  # doublon supprimé
    assert exercise["videos"][0]["durationSeconds"] == 12.5
    assert [c["comment"] for c in exercise["exerciseComments"]] == ["Top"]
    assert exercise["aliases"] == ["Curl"]
    assert normalize_exercise({**EXERCISE_INFO, "translations": []}) is None


async def test_catalog_from_cache_hides_raw_records(client: httpx.AsyncClient, db: Any) -> None:
    await db.wgerExercises.insert_many([fake_exercise(1), fake_exercise(2)])
    body = (await client.get("/exercises")).json()
    assert body["source"] == "wger-cache" and len(body["exercises"]) == 2
    assert "translationRecords" not in body["exercises"][0]

    detail = await client.get("/exercises/exercise-2")
    assert detail.status_code == 200 and detail.json()["sourceId"] == 2
    assert (await client.get("/exercises/no-id-here")).status_code == 404


@respx.mock
async def test_unknown_exercise_falls_back_to_wger(client: httpx.AsyncClient, db: Any) -> None:
    respx.get(f"{WGER}/exerciseinfo/404/").mock(return_value=httpx.Response(404))
    assert (await client.get("/exercises/ghost-404")).status_code == 404

    respx.get(f"{WGER}/exerciseinfo/91/").mock(return_value=httpx.Response(200, json=EXERCISE_INFO))
    respx.get(f"{WGER}/video/").mock(return_value=httpx.Response(200, json={"count": 0, "results": []}))
    respx.get(f"{WGER}/exercise-translation/").mock(
        return_value=httpx.Response(200, json={"count": 2, "results": EXERCISE_INFO["translations"]})
    )
    respx.get(f"{WGER}/exercisecomment/").mock(return_value=httpx.Response(200, json={"count": 0, "results": []}))
    live = await client.get("/exercises/curl-91")
    assert live.status_code == 200 and live.json()["name"] == "Curl biceps à l'haltère"


@respx.mock
async def test_metadata_is_cached(client: httpx.AsyncClient, db: Any) -> None:
    for path in ("muscle", "equipment", "exercisecategory"):
        respx.get(f"{WGER}/{path}/").mock(return_value=httpx.Response(200, json={"count": 1, "results": [{"id": 1}]}))
    first = (await client.get("/exercises/metadata")).json()
    second = (await client.get("/exercises/metadata")).json()
    assert first["source"] == "wger" and second["source"] == "wger-cache"
    assert second["muscles"] == [{"id": 1}]


@respx.mock
async def test_featured_exercise(client: httpx.AsyncClient, db: Any) -> None:
    wger._featured_cache = None
    respx.get(f"{WGER}/exerciseinfo/").mock(
        return_value=httpx.Response(200, json={"count": 1, "results": [EXERCISE_INFO]})
    )
    respx.get(f"{WGER}/video/").mock(return_value=httpx.Response(200, json={"count": 0, "results": []}))
    response = await client.get("/exercises/featured")
    assert response.status_code == 200
    assert response.json()["exercise"]["sourceId"] == 91
    assert "videoRecords" not in response.json()["exercise"]
    wger._featured_cache = None


async def test_sync_requires_internal_secret(client: httpx.AsyncClient, db: Any) -> None:
    assert (await client.post("/exercises/sync")).status_code == 403


@respx.mock
async def test_sync_catalog(client: httpx.AsyncClient, db: Any) -> None:
    def page(results: list[dict]) -> httpx.Response:
        return httpx.Response(200, json={"count": len(results), "results": results})

    summary = {
        "id": 91,
        "uuid": "ex-91",
        "created": "2024-01-01",
        "last_update": "2024-02-01",
        "category": 8,
        "muscles": [1],
        "muscles_secondary": [2],
        "equipment": [3],
        "variation_group": None,
    }
    respx.get(f"{WGER}/exercise/").mock(return_value=page([summary]))
    respx.get(f"{WGER}/exerciseinfo/91/").mock(return_value=httpx.Response(200, json={**EXERCISE_INFO, "videos": []}))
    respx.get(f"{WGER}/video/").mock(
        return_value=page([{"id": 1, "uuid": "v1", "exercise": 91, "video": "https://vid.test/1.mp4"}])
    )
    respx.get(f"{WGER}/exerciseimage/").mock(return_value=page([]))
    respx.get(f"{WGER}/exercisealias/").mock(
        return_value=page([{"id": 4, "uuid": "a4", "translation": 501, "alias": "Curl FR"}])
    )
    respx.get(f"{WGER}/exercisecomment/").mock(return_value=page([]))
    respx.get(f"{WGER}/exercise-translation/").mock(return_value=page(EXERCISE_INFO["translations"]))
    respx.get(f"{WGER}/trophy/").mock(return_value=page([{"id": 1, "name": "T", "description": "1", "order": 1}]))
    for path in ("muscle", "equipment", "exercisecategory"):
        respx.get(f"{WGER}/{path}/").mock(return_value=page([{"id": 1, "name": path}]))

    response = await client.post("/exercises/sync", headers=INTERNAL_HEADERS)
    assert response.status_code == 200, response.text
    assert response.json()["summary"] == {
        "exercises": 1,
        "videos": 1,
        "comments": 0,
        "translations": 2,
        "images": 2,
        "aliases": 1,
        "muscles": 1,
        "equipment": 1,
        "categories": 1,
        "trophies": 1,
    }
    stored = await db.wgerExercises.find_one({"sourceId": 91})
    assert stored["lastUpdate"] == "2024-02-01" and stored["aliases"] == ["Curl", "Curl FR"]
    assert await db.wgerVideos.count_documents({}) == 1
    assert (await db.wgerCatalogMetadata.find_one({"key": "catalog"}))["syncedAt"] is not None


@respx.mock
async def test_wger_outage_returns_503(client: httpx.AsyncClient, db: Any) -> None:
    respx.get(f"{WGER}/exercise/").mock(side_effect=httpx.ConnectTimeout("timeout"))
    for path in ("video", "exerciseimage", "exercisealias", "exercisecomment", "exercise-translation"):
        respx.get(f"{WGER}/{path}/").mock(return_value=httpx.Response(200, json={"count": 0, "results": []}))
    response = await client.get("/exercises")
    assert response.status_code == 503
    assert response.json() == {"error": "Le catalogue Wger est temporairement indisponible."}
