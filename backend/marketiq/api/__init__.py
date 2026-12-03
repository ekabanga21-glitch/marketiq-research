from fastapi import APIRouter

from marketiq.api.routers import automation, filings, intelligence, markets, news, notebook, research, sources, supply, workspace

api_router = APIRouter(prefix="/api")
api_router.include_router(workspace.router)
api_router.include_router(sources.router)
api_router.include_router(news.router)
api_router.include_router(intelligence.router)
api_router.include_router(markets.router)
api_router.include_router(research.router)
api_router.include_router(notebook.router)
api_router.include_router(filings.router)
api_router.include_router(supply.router)
api_router.include_router(automation.router)
