"""MongoDB client and index registry (every filtered/sorted/unique field is indexed here)."""
import logging

from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import ASCENDING, DESCENDING, IndexModel

from marketiq.core.config import DB_NAME, MONGO_URL

client = AsyncIOMotorClient(MONGO_URL)
db = client[DB_NAME]

INDEXES: dict[str, list[IndexModel]] = {
    "schema_migrations": [IndexModel([("migration_id", ASCENDING)], name="migration_id", unique=True)],
    "owner_identity": [IndexModel([("user_id", ASCENDING), ("env", ASCENDING)], name="user_env", unique=True)],
    "user_preferences": [IndexModel([("user_id", ASCENDING)], name="user_id", unique=True)],
    "dashboard_layouts": [IndexModel([("user_id", ASCENDING)], name="user_id", unique=True)],
    "provider_configs": [IndexModel([("provider_id", ASCENDING)], name="provider_id", unique=True)],
    "api_usage": [
        IndexModel([("occurred_at", DESCENDING)], name="occurred_desc"),
        IndexModel([("provider_id", ASCENDING), ("occurred_at", DESCENDING)], name="provider_occurred"),
    ],
    "notifications": [IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)], name="user_created")],
    "app_logs": [IndexModel([("created_at", DESCENDING)], name="created_desc")],
    "ai_analyses": [
        IndexModel([("cache_key", ASCENDING)], name="cache_key", unique=True),
        IndexModel([("task", ASCENDING), ("created_at", DESCENDING)], name="task_created"),
    ],
}


async def ensure_indexes(database=db) -> None:
    for collection, models in INDEXES.items():
        for model in models:
            try:
                await database[collection].create_indexes([model])
            except Exception as exc:
                logging.getLogger(__name__).error("ensure_indexes(%s.%s): %s", collection, model.document["name"], exc)
