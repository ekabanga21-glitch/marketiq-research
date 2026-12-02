"""Security headers and in-memory request rate limiting."""
import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from marketiq.core.config import RATE_LIMIT_READ_PER_MINUTE, RATE_LIMIT_WRITE_PER_MINUTE

CLERK_PROXY_PREFIX = "/api/__clerk"

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Cache-Control": "no-store",
    "X-Robots-Tag": "noindex, nofollow",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


class SlidingWindowLimiter:
    def __init__(self, window_seconds: int = 60):
        self.window = window_seconds
        self.hits: dict[str, deque] = defaultdict(deque)

    def allow(self, key: str, limit: int) -> tuple[bool, int]:
        now = time.monotonic()
        bucket = self.hits[key]
        while bucket and now - bucket[0] > self.window:
            bucket.popleft()
        if len(bucket) >= limit:
            return False, int(self.window - (now - bucket[0])) + 1
        bucket.append(now)
        return True, 0


class RegistrationBlockMiddleware(BaseHTTPMiddleware):
    """Production relay: reject Clerk sign-up calls once the owner exists (sign-in, reset and sign-out unaffected)."""

    async def dispatch(self, request: Request, call_next):
        from marketiq.auth.registration import state as registration
        if request.url.path.startswith(f"{CLERK_PROXY_PREFIX}/v1/client/sign_ups") and registration["owner_exists"] is not False:
            return JSONResponse({"errors": [{"code": "registration_closed", "message": "Registration is closed"}]}, status_code=403)
        return await call_next(request)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        if not request.url.path.startswith(CLERK_PROXY_PREFIX):
            for name, value in SECURITY_HEADERS.items():
                response.headers.setdefault(name, value)
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, limiter: SlidingWindowLimiter | None = None):
        super().__init__(app)
        self.limiter = limiter or SlidingWindowLimiter()

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if not path.startswith("/api") or path.startswith(CLERK_PROXY_PREFIX) or request.method == "OPTIONS":
            return await call_next(request)
        is_write = request.method in {"POST", "PUT", "PATCH", "DELETE"}
        limit = RATE_LIMIT_WRITE_PER_MINUTE if is_write else RATE_LIMIT_READ_PER_MINUTE
        allowed, retry_after = self.limiter.allow(f"{client_ip(request)}:{'w' if is_write else 'r'}", limit)
        if not allowed:
            return JSONResponse({"detail": "Rate limit exceeded"}, status_code=429, headers={"Retry-After": str(retry_after)})
        return await call_next(request)
