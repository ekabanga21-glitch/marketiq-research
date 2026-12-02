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


async def m0003_phase4_providers(database):
    await m0001_provider_configs(database)
    # Owner-authorized Phase 4 sources (collection still requires each key to be configured).
    for pid in ("fred", "eodhd", "alpha_vantage", "imf", "finnhub"):
        await database.provider_configs.update_one({"provider_id": pid}, {"$set": {"enabled": True, "updated_at": utcnow()}})
    for pid, limit in (("eodhd", 18), ("alpha_vantage", 20), ("fred", 1500)):
        await database.provider_configs.update_one({"provider_id": pid}, {"$set": {"daily_request_limit": limit}})


async def m0004_phase5_sec(database):
    await m0001_provider_configs(database)
    await database.provider_configs.update_one({"provider_id": "sec_edgar"}, {"$set": {"enabled": True, "daily_request_limit": 2000, "updated_at": utcnow()}})


MIGRATIONS = [("0001_provider_configs", m0001_provider_configs), ("0002_news_provider_configs", m0001_provider_configs),
              ("0003_phase4_providers", m0003_phase4_providers), ("0004_phase5_sec", m0004_phase5_sec)]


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
