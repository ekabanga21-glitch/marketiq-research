"""MarketIQ backend entrypoint (supervisor runs `uvicorn server:app` from /app/backend)."""
import asyncio
from contextlib import suppress

from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware

from marketiq.core.config import APP_NAME, APP_VERSION, CORS_ORIGINS, environment
from marketiq.core.logging import configure_logging
from fastapi.responses import JSONResponse

from marketiq.core.db import SandboxBlocked, client, db, ensure_indexes, sandbox_db
from marketiq.core.security import RateLimitMiddleware, RegistrationBlockMiddleware, SecurityHeadersMiddleware
from marketiq.auth.registration import keep_registration_closed
from marketiq.migrations.runner import run_migrations
from marketiq.api import api_router

try:  # launched as `backend.server` (the default)
    from backend.clerk_auth import clerk_router
except ModuleNotFoundError:  # launched from inside backend/ as `server`
    from clerk_auth import clerk_router

configure_logging()

app = FastAPI(title=APP_NAME, version=APP_VERSION, docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(api_router)
app.include_router(clerk_router)  # /api/clerk/config and /api/__clerk/*

app.add_middleware(RateLimitMiddleware)
app.add_middleware(RegistrationBlockMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_credentials=False,
    allow_origins=CORS_ORIGINS,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)



@app.exception_handler(SandboxBlocked)
async def _sandbox_blocked(request, exc):
    return JSONResponse(status_code=403, content={"detail": str(exc)})

async def _bootstrap():
    await ensure_indexes(db)
    await run_migrations(db)
    if environment() == "preview":
        await ensure_indexes(sandbox_db)
        await run_migrations(sandbox_db)
    await keep_registration_closed()


@app.on_event("startup")
async def startup():
    app.state.boot_task = asyncio.create_task(_bootstrap())


@app.on_event("shutdown")
async def shutdown():
    app.state.boot_task.cancel()
    with suppress(asyncio.CancelledError):
        await app.state.boot_task
    client.close()
