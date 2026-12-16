"""FastAPI application entrypoint for GradSignal."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.db import Database
from app.routers import applications, jobs, profile, settings

STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app(db_path: Path | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        application.state.db = Database(db_path=db_path)
        application.state.db.get_profile("default")
        yield

    application = FastAPI(
        title="GradSignal — LinkedIn Fresher Application Copilot",
        version="0.1.0",
        lifespan=lifespan,
    )

    # Allow local web UI and Chrome extension (on linkedin.com) to call the local server.
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(profile.router)
    application.include_router(jobs.router)
    application.include_router(applications.router)
    application.include_router(settings.router)

    if STATIC_DIR.exists():
        application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @application.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "gradsignal"}

    @application.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    return application


app = create_app()
