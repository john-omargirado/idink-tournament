import threading
import webbrowser
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.app.config import (
    APP_VERSION,
    get_changelog_path,
    get_data_directory,
    get_resource_directory,
)
from backend.app.database import read_schema_version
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
        app.state.data_directory = resolved_data_directory
        if browser_url:
            timer = threading.Timer(0.5, webbrowser.open, args=(browser_url,))
            timer.daemon = True
            timer.start()
        yield

    application = FastAPI(title="IDink Tournament Manager", lifespan=lifespan)
    application.mount(
        "/assets",
        StaticFiles(directory=static_directory, check_dir=False),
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
                    "code": (
                        "service_unavailable"
                        if error.status_code == 503
                        else "http_error"
                    ),
                    "message": str(error.detail),
                    "details": {},
                }
            },
        )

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

    return application


app = create_app()
