from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth import current_user, require_dashboard
from app.db import make_engine
from app.routers import damages, dashboard, inspections, reports, tread, tyres, video
from app.settings import ApiSettings


def _app_logging() -> None:
    """INFO for the app's own loggers (rodi.*): timings of the video AI pass and sidewall reads."""
    log = logging.getLogger("rodi")
    log.setLevel(logging.INFO)
    if not log.handlers:
        h = logging.StreamHandler()
        h.setFormatter(logging.Formatter("%(levelname)s:     %(name)s: %(message)s"))
        log.addHandler(h)
        log.propagate = False


def create_app(settings: ApiSettings | None = None) -> FastAPI:
    _app_logging()
    settings = settings or ApiSettings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = settings
        app.state.engine = make_engine(settings)
        yield
        app.state.engine.dispose()

    app = FastAPI(title="Rodi Vision API", lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins,
                       allow_methods=["*"], allow_headers=["*"])

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    staff = [Depends(current_user)]  # Auth0 access token when configured (app/auth.py)
    for r in (inspections.router, tyres.router, tread.router, damages.router, reports.router, video.router):
        app.include_router(r, dependencies=staff)
    app.include_router(dashboard.router, dependencies=[Depends(require_dashboard)])
    app.include_router(reports.public)  # the customer's report link and its photos
    return app
