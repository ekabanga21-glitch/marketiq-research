"""OpenAI Responses API client with strict JSON-schema output, timeouts and bounded retries (owner's own key)."""
import asyncio
import json
import os

import httpx

from marketiq.core.db import assert_external_allowed

from marketiq.ai.schemas import TokenUsage


class ProviderCallError(Exception):
    def __init__(self, message: str, usage: TokenUsage | None = None, attempts: int = 1, status_code: int | None = None):
        super().__init__(message)
        self.usage, self.attempts, self.status_code = usage, attempts, status_code


def _usage(body: dict) -> TokenUsage:
    u = body.get("usage") or {}
    return TokenUsage(input_tokens=int(u.get("input_tokens", 0)), output_tokens=int(u.get("output_tokens", 0)),
                      cached_tokens=int((u.get("input_tokens_details") or {}).get("cached_tokens", 0)))


def _output_text(body: dict) -> str:
    for item in body.get("output", []):
        if item.get("type") != "message":
            continue
        for part in item.get("content", []):
            if part.get("type") == "refusal":
                raise ValueError("Model refused the request")
            if part.get("type") == "output_text":
                return part["text"]
    raise ValueError("No output text in response")


class OpenAIResponsesClient:
    def __init__(self, transport: httpx.AsyncBaseTransport | None = None, backoff_seconds: float = 2.0):
        self.transport, self.backoff = transport, backoff_seconds

    async def complete_json(self, *, model: str, system: str, user: str, schema_name: str, schema: dict,
                            max_output_tokens: int, timeout_s: int, reasoning_effort: str, max_retries: int):
        assert_external_allowed()
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            raise ProviderCallError("OpenAI API key not configured", attempts=0)
        payload = {"model": model, "instructions": system, "input": user, "max_output_tokens": max_output_tokens,
                   "store": False, "reasoning": {"effort": reasoning_effort},
                   "text": {"format": {"type": "json_schema", "name": schema_name, "strict": True, "schema": schema}}}
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        async with httpx.AsyncClient(base_url="https://api.openai.com/v1", headers=headers, transport=self.transport,
                                     timeout=httpx.Timeout(timeout_s, connect=10)) as http:
            for attempt in range(max_retries + 1):
                try:
                    r = await http.post("/responses", json=payload)
                except (httpx.TimeoutException, httpx.NetworkError) as exc:
                    # Only connection failures are retried: a read timeout may already be billed by the provider.
                    if attempt == max_retries or not isinstance(exc, (httpx.ConnectError, httpx.ConnectTimeout)):
                        raise ProviderCallError(f"Network error: {type(exc).__name__}", attempts=attempt + 1)
                    await asyncio.sleep(self.backoff * 2 ** attempt)
                    continue
                if (r.status_code in (408, 409, 429) or r.status_code >= 500) and attempt < max_retries:
                    await asyncio.sleep(float(r.headers.get("retry-after", self.backoff * 2 ** attempt)))
                    continue
                break
        attempts = attempt + 1
        if not r.is_success:
            try:
                msg = (r.json().get("error") or {}).get("message", "")[:200]
            except ValueError:
                msg = ""
            raise ProviderCallError(f"OpenAI HTTP {r.status_code}: {msg}", attempts=attempts, status_code=r.status_code)
        body = r.json()
        usage = _usage(body)
        if body.get("status") != "completed":
            reason = (body.get("incomplete_details") or {}).get("reason", body.get("status"))
            raise ProviderCallError(f"Response incomplete: {reason}", usage, attempts, r.status_code)
        try:
            return json.loads(_output_text(body)), usage, attempts
        except ValueError as exc:
            raise ProviderCallError(str(exc), usage, attempts, r.status_code)
