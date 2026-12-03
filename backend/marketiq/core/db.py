"""MongoDB client and index registry (every filtered/sorted/unique field is indexed here)."""
import logging
from contextvars import ContextVar

from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import ASCENDING, DESCENDING, TEXT, IndexModel

from marketiq.core.config import DB_NAME, MONGO_URL

client = AsyncIOMotorClient(MONGO_URL)
owner_db = client[DB_NAME]
# Preview QA identities are routed to this separate database; they can never reach owner records.
sandbox_db = client[f"{DB_NAME}_qa_sandbox"]
_active = ContextVar("marketiq_db", default=None)


class _ScopedDB:
    """Resolves to the owner database unless the current request belongs to a QA sandbox identity."""

    def _target(self):
        t = _active.get()
        return owner_db if t is None else t

    def __getattr__(self, name):
        return getattr(self._target(), name)

    def __getitem__(self, name):
        return self._target()[name]


db = _ScopedDB()


def use_sandbox() -> None:
    _active.set(sandbox_db)


class SandboxBlocked(Exception):
    pass


def assert_external_allowed() -> None:
    """Every outbound provider/AI request passes here; the preview QA sandbox may only use cached data."""
    t = _active.get()
    if t is not None and t.name == sandbox_db.name:
        raise SandboxBlocked("External provider requests are disabled for the preview QA sandbox identity")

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
    "news_articles": [
        IndexModel([("normalized_url", ASCENDING)], name="normalized_url", unique=True),
        IndexModel([("provider_id", ASCENDING), ("provider_article_id", ASCENDING)], name="provider_article", unique=True,
                   partialFilterExpression={"provider_article_id": {"$type": "string"}}),
        IndexModel([("content_hash", ASCENDING)], name="content_hash"),
        IndexModel([("published_at", DESCENDING)], name="published_desc"),
        IndexModel([("event_id", ASCENDING)], name="event_id"),
        IndexModel([("ai_status", ASCENDING)], name="ai_status"),
        IndexModel([("headline", TEXT), ("description", TEXT), ("publisher", TEXT)], name="article_text"),
    ],
    "news_events": [IndexModel([("last_published_at", DESCENDING)], name="last_published_desc"), IndexModel([("quality", ASCENDING)], name="quality")],
    "research_projects": [IndexModel([("deleted_at", ASCENDING), ("status", ASCENDING), ("updated_at", DESCENDING)], name="proj_list")],
    "research_items": [IndexModel([("project_id", ASCENDING), ("created_at", ASCENDING)], name="item_proj")],
    "research_evidence": [IndexModel([("project_id", ASCENDING), ("created_at", DESCENDING)], name="ev_proj")],
    "research_activity": [IndexModel([("project_id", ASCENDING), ("at", DESCENDING)], name="act_proj")],
    "research_outputs": [IndexModel([("project_id", ASCENDING), ("updated_at", DESCENDING)], name="out_proj")],
    "research_ai_drafts": [IndexModel([("project_id", ASCENDING), ("created_at", DESCENDING)], name="draft_proj")],
    "sec_filings": [IndexModel([("instrument_id", ASCENDING), ("filed", DESCENDING)], name="filing_inst")],
    "filing_documents": [IndexModel([("accession", ASCENDING)], name="doc_acc")],
    "sc_entities": [IndexModel([("norm", ASCENDING)], name="ent_norm"), IndexModel([("instrument_id", ASCENDING)], name="ent_inst")],
    "sc_relationships": [IndexModel([("source_id", ASCENDING)], name="rel_src"), IndexModel([("target_id", ASCENDING)], name="rel_tgt")],
    "sc_risks": [IndexModel([("entity_id", ASCENDING)], name="risk_ent")],
    "price_history": [IndexModel([("instrument_id", ASCENDING), ("date", ASCENDING)], name="inst_date", unique=True)],
    "econ_observations": [IndexModel([("series_id", ASCENDING), ("date", ASCENDING)], name="series_date", unique=True),
                          IndexModel([("series_id", ASCENDING), ("realtime_start", ASCENDING)], name="series_rt")],
    "econ_calendar": [IndexModel([("release_id", ASCENDING), ("date", ASCENDING)], name="release_date", unique=True), IndexModel([("date", ASCENDING)], name="date")],
    "econ_forecasts": [IndexModel([("institution", ASCENDING), ("indicator", ASCENDING), ("country", ASCENDING), ("year", ASCENDING)], name="key", unique=True)],
    "instrument_master": [IndexModel([("ticker", ASCENDING)], name="ticker"), IndexModel([("asset_class", ASCENDING)], name="asset_class")],
    "consensus_estimates": [IndexModel([("instrument_id", ASCENDING), ("period", ASCENDING)], name="inst_period")],
    "theme_runs": [IndexModel([("period", ASCENDING), ("generated_at", DESCENDING)], name="period_generated")],
    "ai_reservations": [IndexModel([("status", ASCENDING), ("created_at", DESCENDING)], name="status_created")],
    "ingestion_runs": [IndexModel([("started_at", DESCENDING)], name="started_desc")],
    "briefings": [IndexModel([("period_key", ASCENDING)], name="period_key", unique=True, partialFilterExpression={"period_key": {"$type": "string"}}),
                  IndexModel([("kind", ASCENDING), ("generated_at", DESCENDING)], name="kind_generated")],
    "alerts": [IndexModel([("dedupe_key", ASCENDING)], name="dedupe_key", unique=True), IndexModel([("created_at", DESCENDING)], name="created_desc")],
    "automation_runs": [IndexModel([("started_at", DESCENDING)], name="started_desc")],
    "cron_runs": [IndexModel([("run_id", ASCENDING)], name="run_id", unique=True)],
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
