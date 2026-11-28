from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.db import make_engine
from app.routers import damages, dashboard, inspections, reports, tread, tyres
from app.settings import ApiSettings


def create_app(settings: ApiSettings | None = None) -> FastAPI:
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

    app.include_router(inspections.router)
    app.include_router(tyres.router)
    app.include_router(tread.router)
    app.include_router(damages.router)
    app.include_router(reports.router)
    app.include_router(dashboard.router)
    return app
