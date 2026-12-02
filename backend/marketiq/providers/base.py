"""Provider adapter contract: standardized observations, request tracking, retries with backoff."""
import asyncio
from datetime import datetime
from enum import Enum
from typing import Any, Optional

import httpx

from marketiq.core.db import assert_external_allowed
from pydantic import BaseModel

from marketiq.usage.service import check_allowance, record_usage


class DataStatus(str, Enum):
    LIVE = "live"
    DELAYED = "delayed"
    EOD = "eod"
    HISTORICAL = "historical"
    STALE = "stale"
    MISSING = "missing"
    DEMO = "demo"


class Observation(BaseModel):
    provider_id: str
    instrument: str
    value: Optional[float]
    unit: str
    currency: Optional[str] = None
    observed_at: datetime
    published_at: Optional[datetime] = None
    retrieved_at: datetime
    data_status: DataStatus
    proxy_for: Optional[str] = None  # e.g. "S&P 500" when instrument is SPY
    source_url: Optional[str] = None


class ProviderSuspended(Exception):
    pass


class ProviderAdapter:
    provider_id: str = ""
    base_url: str = ""
    max_retries: int = 3
    backoff_seconds: float = 1.0

    def __init__(self, database, transport: httpx.AsyncBaseTransport | None = None):
        self.db = database
        self.transport = transport

    def default_headers(self) -> dict[str, str]:
        return {}

    async def get_json(self, path: str, params: dict[str, Any] | None = None, operation: str = "request") -> Any:
        response = await self.request(path, params, operation)
        response.raise_for_status()
        return response.json()

    async def request(self, path: str, params: dict[str, Any] | None = None, operation: str = "request",
                      headers: dict[str, str] | None = None) -> httpx.Response:
        assert_external_allowed()
        allowed, reason = await check_allowance(self.db, self.provider_id)
        if not allowed:
            raise ProviderSuspended(reason)
        async with httpx.AsyncClient(base_url=self.base_url, timeout=20, transport=self.transport, headers=self.default_headers()) as http:
            for attempt in range(self.max_retries + 1):
                response = await http.get(path, params=params, headers=headers)
                retryable = response.status_code == 429 or response.status_code >= 500
                if not retryable or attempt == self.max_retries:
                    break
                delay = float(response.headers.get("Retry-After", self.backoff_seconds * 2 ** attempt))
                await asyncio.sleep(delay)
        await record_usage(self.db, provider_id=self.provider_id, category="data", operation=operation,
                           units=attempt + 1, unit_type="requests", estimated_cost_usd=0.0,
                           success=response.is_success or response.status_code == 304, status_code=response.status_code)
        return response
