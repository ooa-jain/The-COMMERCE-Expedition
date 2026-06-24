"""MongoDB connection using Motor (async PyMongo)."""
from __future__ import annotations

from typing import Optional

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING, IndexModel

from .config import settings


class _Database:
    """Holds a single Motor client + database handle for the app's lifetime."""

    client: Optional[AsyncIOMotorClient] = None
    db: Optional[AsyncIOMotorDatabase] = None


state = _Database()


async def connect_to_mongo() -> None:
    """Open the Motor client and create indexes."""
    state.client = AsyncIOMotorClient(
        settings.MONGO_URI,
        serverSelectionTimeoutMS=8000,
        uuidRepresentation="standard",
    )
    state.db = state.client[settings.DB_NAME]

    # Indexes — keep read paths fast even at 10k concurrent users.
    await state.db[settings.RESPONSES_COLLECTION].create_indexes(
        [
            IndexModel([("created_at", DESCENDING)], name="created_at_desc"),
            IndexModel([("name", ASCENDING)], name="name_asc"),
            IndexModel([("dept", ASCENDING)], name="dept_asc"),
        ]
    )
    await state.db[settings.ADMIN_SESSIONS_COLLECTION].create_indexes(
        [
            IndexModel([("token", ASCENDING)], unique=True, name="token_unique"),
            IndexModel([("expires_at", ASCENDING)], name="expires_at_asc"),
        ]
    )


async def close_mongo_connection() -> None:
    if state.client is not None:
        state.client.close()
        state.client = None
        state.db = None


def get_db() -> AsyncIOMotorDatabase:
    if state.db is None:
        raise RuntimeError("Database has not been initialised — call connect_to_mongo() first.")
    return state.db
