"""Client MongoDB asynchrone (PyMongo) partagé par toute l'application."""

from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import Settings

Database = AsyncDatabase


class Mongo:
    client: AsyncMongoClient | None = None
    db: AsyncDatabase | None = None


mongo = Mongo()


def connect(settings: Settings) -> AsyncDatabase:
    mongo.client = AsyncMongoClient(
        settings.MONGODB_URI,
        tz_aware=True,
        serverSelectionTimeoutMS=settings.MONGODB_TIMEOUT_MS,
        connectTimeoutMS=settings.MONGODB_TIMEOUT_MS,
        socketTimeoutMS=30_000,
        maxPoolSize=10,
        appname="coachai-backend",
    )
    mongo.db = mongo.client[settings.MONGODB_DB]
    return mongo.db


async def close() -> None:
    if mongo.client is not None:
        await mongo.client.close()
    mongo.client = None
    mongo.db = None


def get_client() -> AsyncMongoClient:
    if mongo.client is None:
        raise RuntimeError("MongoDB n'est pas initialisé.")
    return mongo.client


def get_db() -> AsyncDatabase:
    if mongo.db is None:
        raise RuntimeError("MongoDB n'est pas initialisé.")
    return mongo.db
