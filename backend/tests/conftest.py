"""Tests d'intégration contre un vrai MongoDB (replica set requis pour les transactions).

Lancer une base de test : voir README (docker run ... mongo:8 --replSet rs0).
L'URI est lue dans TEST_MONGODB_URI (par défaut mongodb://127.0.0.1:27018/?directConnection=true).
"""

import os

os.environ.update(
    APP_ENV="test",
    MONGODB_URI=os.environ.get("TEST_MONGODB_URI", "mongodb://127.0.0.1:27018/?directConnection=true"),
    MONGODB_DB="coachai_test",
    MONGODB_TIMEOUT_MS="3000",
    JWT_SECRET="test-jwt-secret-0123456789-abcdefghij",
    INTERNAL_API_SECRET="test-internal-secret-0123",
    SMTP_USER="",
    SMTP_PASSWORD="",
    WGER_API_URL="https://wger.test/api/v2",
    FRONTEND_URL="http://front.test",
)

from collections.abc import AsyncIterator  # noqa: E402
from typing import Any  # noqa: E402

import httpx  # noqa: E402
import pytest  # noqa: E402
from asgi_lifespan import LifespanManager  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db import mongo  # noqa: E402
from app.main import create_app  # noqa: E402
from app.utils.dates import utcnow  # noqa: E402

INTERNAL_HEADERS = {"X-Internal-Secret": "test-internal-secret-0123"}
PASSWORD = "Kinetic2026"


@pytest.fixture(scope="session")
async def client() -> AsyncIterator[httpx.AsyncClient]:
    app = create_app()
    async with LifespanManager(app):
        try:
            await mongo.get_db().command({"ping": 1})
        except Exception as exc:  # pragma: no cover - message d'aide
            pytest.exit(f"MongoDB de test injoignable ({os.environ['MONGODB_URI']}) : {exc}", returncode=2)
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test/api/v1") as http:
            yield http


@pytest.fixture
async def db(client: httpx.AsyncClient) -> Any:
    database = mongo.get_db()
    for name in await database.list_collection_names():
        await database[name].delete_many({})
    return database


async def create_user(
    db: Any, email: str = "ada@example.com", *, verified: bool = True, onboarded: bool = False, **profile: Any
) -> str:
    result = await db.users.insert_one(
        {
            "name": "Ada",
            "email": email,
            "passwordHash": hash_password(PASSWORD),
            "emailVerified": utcnow() if verified else None,
            "image": None,
            "createdAt": utcnow(),
        }
    )
    user_id = str(result.inserted_id)
    await db.userProfiles.insert_one(
        {
            "userId": user_id,
            "level": "debutant",
            "goal": "sante",
            "equipment": ["bodyweight"],
            "streak": 0,
            "onboardingDone": onboarded,
            "updatedAt": utcnow(),
            **profile,
        }
    )
    return user_id


async def login(client: httpx.AsyncClient, email: str = "ada@example.com") -> dict[str, str]:
    response = await client.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
async def auth_headers(client: httpx.AsyncClient, db: Any) -> dict[str, str]:
    await create_user(db, onboarded=True, age=30, height=175, weight=72)
    return await login(client)


def fake_exercise(source_id: int, category: str = "force", equipment: str = "bodyweight", **extra: Any) -> dict:
    """Exercice au format normalisé stocké dans wgerExercises."""
    return {
        "id": f"wger-{source_id}",
        "slug": f"exercise-{source_id}",
        "name": f"Exercise {source_id}",
        "emoji": "🏋️",
        "category": category,
        "equipment": equipment,
        "muscles": [f"muscle-{source_id}"],
        "equipmentNames": [],
        "imageUrl": None,
        "videoUrls": [],
        "videos": [],
        "sourceId": source_id,
        "uuid": f"uuid-{source_id}",
        "translationRecords": [{"id": 1}],
        **extra,
    }
