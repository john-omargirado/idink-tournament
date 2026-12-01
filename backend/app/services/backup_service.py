import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

AUTOMATIC_BACKUP_LIMIT = 20


def create_automatic_backup(
    database_path: Path,
    backup_directory: Path,
    now: datetime | None = None,
) -> Path | None:
    if not database_path.exists() or database_path.stat().st_size == 0:
        return None

    backup_directory.mkdir(parents=True, exist_ok=True)
    timestamp = (now or datetime.now(timezone.utc)).strftime("%Y%m%dT%H%M%S%fZ")
    backup_path = backup_directory / f"auto_{timestamp}.sqlite3"
    with closing(sqlite3.connect(database_path)) as source, closing(
        sqlite3.connect(backup_path)
    ) as target:
        source.backup(target)

    prune_automatic_backups(backup_directory)
    return backup_path


def prune_automatic_backups(backup_directory: Path) -> None:
    backups = sorted(backup_directory.glob("auto_*.sqlite3"), reverse=True)
    for old_backup in backups[AUTOMATIC_BACKUP_LIMIT:]:
        old_backup.unlink()


def restore_backup(backup_path: Path, database_path: Path) -> None:
    with closing(sqlite3.connect(backup_path)) as source, closing(
        sqlite3.connect(database_path)
    ) as target:
        source.backup(target)


def remove_database(database_path: Path) -> None:
    _remove_sqlite_sidecars(database_path)
    if database_path.exists():
        database_path.unlink()


def _remove_sqlite_sidecars(database_path: Path) -> None:
    for suffix in ("-wal", "-shm"):
        sidecar = Path(f"{database_path}{suffix}")
        if sidecar.exists():
            sidecar.unlink()
