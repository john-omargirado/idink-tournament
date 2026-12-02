import asyncio
import threading
import webbrowser
from contextlib import asynccontextmanager
from contextlib import suppress
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.app.api.auth import router as auth_router
from backend.app.api.audit import router as audit_router
from backend.app.api.draws import router as draws_router
from backend.app.api.entries import router as entries_router
from backend.app.api.matches import organizer_router as matches_organizer_router
from backend.app.api.matches import public_router as matches_public_router
from backend.app.api.players import router as players_router
from backend.app.api.settings import router as settings_router
from backend.app.api.scheduling import organizer_router as scheduling_organizer_router
from backend.app.api.scheduling import public_router as scheduling_public_router
from backend.app.api.skill_levels import router as skill_levels_router
from backend.app.api.tournaments import router as tournaments_router
from backend.app.config import (
    APP_VERSION,
    get_changelog_path,
    get_data_directory,
    get_resource_directory,
)
from backend.app.database import (
    create_database_engine,
    create_session_factory,
    read_schema_version,
)
from backend.app.services.event_publisher import NoOpEventPublisher
from backend.app.services.snapshot_service import run_snapshot_loop
from backend.app.startup import initialize_database


def create_app(
    *,
    initialize: bool = True,
    data_directory: Path | None = None,
    browser_url: str | None = None,
) -> FastAPI:
    resolved_data_directory = data_directory or get_data_directory()
    static_directory = get_resource_directory() / "static"

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if initialize:
            initialize_database(resolved_data_directory)
        database_path = resolved_data_directory / "idink_tournament.db"
        engine = create_database_engine(database_path)
        app.state.data_directory = resolved_data_directory
        app.state.db_engine = engine
        app.state.session_factory = create_session_factory(engine)
        snapshot_task = asyncio.create_task(
            run_snapshot_loop(app.state.session_factory, resolved_data_directory)
        )
        if browser_url:
            timer = threading.Timer(0.5, webbrowser.open, args=(browser_url,))
            timer.daemon = True
            timer.start()
        try:
            yield
        finally:
            snapshot_task.cancel()
            with suppress(asyncio.CancelledError):
                await snapshot_task
            engine.dispose()

    application = FastAPI(title="IDink Tournament Manager", lifespan=lifespan)
    application.state.event_publisher = NoOpEventPublisher()
    application.mount(
        "/assets",
        StaticFiles(directory=static_directory / "assets", check_dir=False),
        name="assets",
    )

    @application.exception_handler(HTTPException)
    async def api_error_handler(
        _request: Request,
        error: HTTPException,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=error.status_code,
            content={
                "error": {
                    "code": getattr(
                        error,
                        "code",
                        "service_unavailable" if error.status_code == 503 else "http_error",
                    ),
                    "message": str(error.detail),
                    "details": getattr(error, "details", {}),
                }
            },
        )

    application.include_router(auth_router)
    application.include_router(settings_router)
    application.include_router(skill_levels_router)
    application.include_router(players_router)
    application.include_router(tournaments_router)
    application.include_router(entries_router)
    application.include_router(draws_router)
    application.include_router(matches_public_router)
    application.include_router(matches_organizer_router)
    application.include_router(scheduling_public_router)
    application.include_router(scheduling_organizer_router)
    application.include_router(audit_router)

    @application.get("/api/system/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @application.get("/api/system/about")
    def about() -> dict[str, str | int]:
        database_path = resolved_data_directory / "idink_tournament.db"
        if not database_path.exists():
            raise HTTPException(status_code=503, detail="The database is not ready.")
        changelog_path = get_changelog_path()
        try:
            changelog = changelog_path.read_text(encoding="utf-8")
            schema_version = read_schema_version(database_path)
        except (OSError, RuntimeError, ValueError) as error:
            raise HTTPException(
                status_code=503,
                detail=f"App information could not be loaded: {error}",
            ) from error
        return {
            "version": APP_VERSION,
            "schema_version": schema_version,
            "changelog": changelog,
        }

    @application.get("/")
    def index() -> FileResponse:
        index_path = static_directory / "index.html"
        if not index_path.is_file():
            raise HTTPException(
                status_code=503,
                detail="The frontend is not built. Run the frontend build first.",
            )
        return FileResponse(index_path)

    @application.get("/{path:path}")
    def spa_fallback(path: str) -> FileResponse:
        if path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint was not found.")
        index_path = static_directory / "index.html"
        if not index_path.is_file():
            raise HTTPException(
                status_code=503,
                detail="The frontend is not built. Run the frontend build first.",
            )
        return FileResponse(index_path)

    return application


app = create_app()
