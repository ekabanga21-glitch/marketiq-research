"""Audit log (app_logs) and in-app notifications."""
from typing import Any, Optional

from marketiq.core.db import db
from marketiq.core.logging import redact
from marketiq.core.models import BaseDocument, utcnow
from datetime import datetime


class AuditEntry(BaseDocument):
    action: str
    actor: str
    details: dict[str, Any] = {}
    created_at: datetime


class Notification(BaseDocument):
    user_id: str
    title: str
    body: str
    category: str = "system"
    importance: str = "info"
    read: bool = False
    created_at: datetime


async def audit(action: str, actor: str, details: Optional[dict[str, Any]] = None) -> None:
    safe = {k: redact(str(v)) for k, v in (details or {}).items()}
    entry = AuditEntry(action=action, actor=actor, details=safe, created_at=utcnow())
    await db.app_logs.insert_one(entry.to_mongo())


async def notify(user_id: str, title: str, body: str, category: str = "system", importance: str = "info") -> None:
    note = Notification(user_id=user_id, title=title, body=body, category=category, importance=importance, created_at=utcnow())
    await db.notifications.insert_one(note.to_mongo())
