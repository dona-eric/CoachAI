from typing import Any

import httpx
import pytest

from app.core.security import verify_password
from app.services import mail
from tests.conftest import INTERNAL_HEADERS, PASSWORD, create_user, login

# Hachages produits par bcryptjs (frontend Next.js) pour le mot de passe "Kinetic2026".
BCRYPTJS_HASHES = [
    "$2b$12$5vp6ZFBjDmGBUjT4KhVshef7svaGhoUc9ooF9w4blCZebyWDJ0hvq",
    "$2b$10$hqxu22M1PWlAxOOoQ63ctOsAkhReEn5.CBGpB78ggFnOlsKzNVzoy",
    "$2a$10$hqxu22M1PWlAxOOoQ63ctOsAkhReEn5.CBGpB78ggFnOlsKzNVzoy",
]


@pytest.mark.parametrize("password_hash", BCRYPTJS_HASHES)
def test_existing_bcryptjs_hashes_are_accepted(password_hash: str) -> None:
    assert verify_password("Kinetic2026", password_hash)
    assert not verify_password("wrong-password1", password_hash)


async def test_health(client: httpx.AsyncClient, db: Any) -> None:
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json()["services"]["database"] == "ok"


async def test_register_verify_login_flow(client: httpx.AsyncClient, db: Any) -> None:
    response = await client.post(
        "/auth/register", json={"name": "  Grace ", "email": " Grace@Example.com ", "password": PASSWORD}
    )
    assert response.status_code == 201, response.text
    user_id = response.json()["userId"]

    user = await db.users.find_one({"email": "grace@example.com"})
    assert user["name"] == "Grace" and user["emailVerified"] is None
    profile = await db.userProfiles.find_one({"userId": user_id})
    assert profile["onboardingDone"] is False and profile["equipment"] == ["bodyweight"]

    # Connexion refusée tant que l'email n'est pas vérifié.
    response = await client.post("/auth/login", json={"email": "grace@example.com", "password": PASSWORD})
    assert response.status_code == 403

    token = (await db.verificationTokens.find_one({"identifier": "grace@example.com"}))["token"]
    bad = await client.post("/auth/verify-email", json={"email": "grace@example.com", "token": "nope"})
    assert bad.status_code == 400
    ok = await client.post("/auth/verify-email", json={"email": "grace@example.com", "token": token})
    assert ok.status_code == 200
    assert await db.verificationTokens.count_documents({}) == 0

    response = await client.post("/auth/login", json={"email": "GRACE@example.com", "password": PASSWORD})
    assert response.status_code == 200
    tokens = response.json()
    assert tokens["user"]["id"] == user_id and tokens["token_type"] == "bearer"

    me = await client.get("/users/me", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert me.json()["email"] == "grace@example.com"

    refreshed = await client.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refreshed.status_code == 200
    # Un jeton d'accès ne peut pas servir de jeton de rafraîchissement, et inversement.
    assert (await client.post("/auth/refresh", json={"refresh_token": tokens["access_token"]})).status_code == 401
    wrong = await client.get("/users/me", headers={"Authorization": f"Bearer {tokens['refresh_token']}"})
    assert wrong.status_code == 401


async def test_register_validation_and_duplicates(client: httpx.AsyncClient, db: Any) -> None:
    weak = await client.post("/auth/register", json={"name": "A", "email": "a@example.com", "password": "short"})
    assert weak.status_code == 422
    assert weak.json()["error"].startswith("Le mot de passe doit contenir")

    bad_email = await client.post("/auth/register", json={"name": "A", "email": "nope", "password": PASSWORD})
    assert bad_email.json()["error"] == "Email invalide."

    await create_user(db, "taken@example.com")
    dup = await client.post("/auth/register", json={"name": "B", "email": "Taken@example.com", "password": PASSWORD})
    assert dup.status_code == 409


async def test_login_errors_do_not_leak(client: httpx.AsyncClient, db: Any) -> None:
    await create_user(db, "pending@example.com", verified=False)
    unknown = await client.post("/auth/login", json={"email": "ghost@example.com", "password": PASSWORD})
    wrong = await client.post("/auth/login", json={"email": "pending@example.com", "password": "Wrong1234"})
    # Mot de passe faux : même réponse qu'un compte inexistant, même si le compte n'est pas vérifié.
    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json() == wrong.json()


async def test_unauthenticated_requests_are_rejected(client: httpx.AsyncClient, db: Any) -> None:
    assert (await client.get("/users/me/profile")).status_code == 401
    bad = await client.get("/users/me/profile", headers={"Authorization": "Bearer not-a-jwt"})
    assert bad.status_code == 401 and bad.json() == {"error": "Non authentifié"}


async def test_forgot_and_reset_password(client: httpx.AsyncClient, db: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    await create_user(db, "reset@example.com")
    sent: dict[str, str] = {}

    async def capture(email: str, token: str) -> None:
        sent.update(email=email, token=token)

    monkeypatch.setattr(mail, "send_password_reset_email", capture)

    unknown = await client.post("/auth/forgot-password", json={"email": "ghost@example.com"})
    known = await client.post("/auth/forgot-password", json={"email": "reset@example.com"})
    assert unknown.json() == known.json()  # ne révèle pas l'existence du compte
    stored = await db.passwordResetTokens.find_one({})
    assert stored["tokenHash"] != sent["token"]  # seul le hash est stocké

    bad = await client.post(
        "/auth/reset-password", json={"email": "reset@example.com", "token": "x", "password": "NewPass123"}
    )
    assert bad.status_code == 400
    ok = await client.post(
        "/auth/reset-password", json={"email": "reset@example.com", "token": sent["token"], "password": "NewPass123"}
    )
    assert ok.status_code == 200
    assert (await client.post("/auth/login", json={"email": "reset@example.com", "password": "NewPass123"})).is_success
    reused = await client.post(
        "/auth/reset-password", json={"email": "reset@example.com", "token": sent["token"], "password": "Other1234"}
    )
    assert reused.status_code == 400


async def test_resend_verification_is_silent(client: httpx.AsyncClient, db: Any) -> None:
    await create_user(db, "pending@example.com", verified=False)
    first = await client.post("/auth/resend-verification", json={"email": "pending@example.com"})
    second = await client.post("/auth/resend-verification", json={"email": "ghost@example.com"})
    assert first.json() == second.json()
    assert await db.verificationTokens.count_documents({"identifier": "pending@example.com"}) == 1


async def test_oauth_sync(client: httpx.AsyncClient, db: Any) -> None:
    payload = {
        "provider": "google",
        "providerAccountId": "g-123",
        "email": "New@Example.com",
        "emailVerified": True,
        "name": "Newbie",
        "image": "https://img.test/a.png",
    }
    assert (await client.post("/auth/oauth", json=payload)).status_code == 403
    assert (await client.post("/auth/oauth", json=payload, headers={"X-Internal-Secret": "wrong"})).status_code == 403

    first = await client.post("/auth/oauth", json=payload, headers=INTERNAL_HEADERS)
    assert first.status_code == 200, first.text
    user_id = first.json()["user"]["id"]
    assert await db.userProfiles.count_documents({"userId": user_id}) == 1
    account = await db.accounts.find_one({"providerAccountId": "g-123"})
    assert str(account["userId"]) == user_id

    again = await client.post("/auth/oauth", json=payload, headers=INTERNAL_HEADERS)
    assert again.json()["user"]["id"] == user_id
    assert await db.users.count_documents({}) == 1


async def test_oauth_links_existing_account_only_when_email_verified(client: httpx.AsyncClient, db: Any) -> None:
    user_id = await create_user(db, "ada@example.com")
    unverified = {"provider": "github", "providerAccountId": "gh-1", "email": "ada@example.com"}
    conflict = await client.post("/auth/oauth", json=unverified, headers=INTERNAL_HEADERS)
    assert conflict.status_code == 409

    verified = {**unverified, "emailVerified": True}
    linked = await client.post("/auth/oauth", json=verified, headers=INTERNAL_HEADERS)
    assert linked.json()["user"]["id"] == user_id
    # Le compte garde son mot de passe : la connexion classique fonctionne toujours.
    await login(client, "ada@example.com")
