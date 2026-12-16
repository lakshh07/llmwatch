from fastapi import Depends, FastAPI

from .auth import require_api_key
from .routes import alerts, events, health, ingest, scores, stats, trends


def create_app() -> FastAPI:
    app = FastAPI(title="LLMWatch")
    app.include_router(health.router)
    app.include_router(
        ingest.router,
        prefix="/v1",
        tags=["Ingest"],
        dependencies=[Depends(require_api_key)],
    )
    app.include_router(
        events.router,
        prefix="/v1",
        tags=["Events"],
        dependencies=[Depends(require_api_key)],
    )
    app.include_router(
        stats.router,
        prefix="/v1",
        tags=["Stats"],
        dependencies=[Depends(require_api_key)],
    )
    app.include_router(
        trends.router,
        prefix="/v1",
        tags=["Trends"],
        dependencies=[Depends(require_api_key)],
    )
    app.include_router(
        scores.router,
        prefix="/v1",
        tags=["Scores"],
        dependencies=[Depends(require_api_key)],
    )
    app.include_router(
        alerts.router,
        prefix="/v1",
        tags=["Alerts"],
        dependencies=[Depends(require_api_key)],
    )
    return app
