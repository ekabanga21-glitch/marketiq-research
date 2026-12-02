from fastapi import APIRouter

from marketiq.api.routers import intelligence, markets, news, research, sources, workspace

api_router = APIRouter(prefix="/api")
api_router.include_router(workspace.router)
api_router.include_router(sources.router)
api_router.include_router(news.router)
api_router.include_router(intelligence.router)
api_router.include_router(markets.router)
api_router.include_router(research.router)
