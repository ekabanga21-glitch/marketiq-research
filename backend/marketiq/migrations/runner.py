"""Numbered, idempotent migrations tracked in `schema_migrations`."""
import logging

from pymongo.errors import DuplicateKeyError

from marketiq.core.models import utcnow
from marketiq.providers.registry import PROVIDERS


async def m0001_provider_configs(database):
    for p in PROVIDERS:
        await database.provider_configs.update_one(
            {"provider_id": p.id},
            {"$setOnInsert": {"provider_id": p.id, "enabled": False,
                              "daily_request_limit": p.default_daily_request_limit, "updated_at": utcnow()}},
            upsert=True,
        )


MIGRATIONS = [("0001_provider_configs", m0001_provider_configs), ("0002_news_provider_configs", m0001_provider_configs)]


async def run_migrations(database) -> list[str]:
    applied = {m["migration_id"] for m in await database.schema_migrations.find({}, {"migration_id": 1}).to_list(1000)}
    done = []
    for migration_id, fn in MIGRATIONS:
        if migration_id in applied:
            continue
        await fn(database)
        try:
            await database.schema_migrations.insert_one({"migration_id": migration_id, "applied_at": utcnow()})
        except DuplicateKeyError:
            pass
        logging.getLogger(__name__).info("Applied migration %s", migration_id)
        done.append(migration_id)
    return done
