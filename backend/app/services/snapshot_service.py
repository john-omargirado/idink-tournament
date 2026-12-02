import asyncio
import logging
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Callable

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from backend.app.models.tournament import Tournament
from backend.app.services.backup_service import create_automatic_backup
from backend.app.startup import DATABASE_FILENAME

SNAPSHOT_INTERVAL_SECONDS = 30 * 60
logger = logging.getLogger(__name__)


def snapshot_if_tournament_in_progress(
    session_factory: sessionmaker[Session],
    data_directory: Path,
    now: datetime | None = None,
) -> Path | None:
    with session_factory() as session:
        is_in_progress = session.scalar(
            select(Tournament.id)
            .where(Tournament.status == "in_progress")
            .limit(1)
        )
    if is_in_progress is None:
        return None
    return create_automatic_backup(
        data_directory / DATABASE_FILENAME,
        data_directory / "backups",
        now,
    )


async def run_snapshot_loop(
    session_factory: sessionmaker[Session],
    data_directory: Path,
    *,
    interval_seconds: int = SNAPSHOT_INTERVAL_SECONDS,
    snapshot: Callable[
        [sessionmaker[Session], Path],
        Path | None,
    ] = snapshot_if_tournament_in_progress,
) -> None:
    while True:
        await asyncio.sleep(interval_seconds)
        try:
            await asyncio.to_thread(snapshot, session_factory, data_directory)
        except (OSError, sqlite3.Error, SQLAlchemyError):
            logger.exception("Automatic tournament snapshot failed.")
