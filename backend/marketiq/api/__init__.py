from fastapi import APIRouter

from marketiq.api.routers import sources, workspace

api_router = APIRouter(prefix="/api")
api_router.include_router(workspace.router)
api_router.include_router(sources.router)
