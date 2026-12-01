import sqlite3
from pathlib import Path

from backend.app.config import CURRENT_SCHEMA_VERSION, StartupError
from backend.app.migrations.runner import upgrade_database
from backend.app.services.backup_service import (
    create_automatic_backup,
    remove_database,
    restore_backup,
)

DATABASE_FILENAME = "idink_tournament.db"


def initialize_database(data_directory: Path) -> Path:
    try:
        data_directory.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise StartupError(f"The app data folder could not be created: {error}") from error
    database_path = data_directory / DATABASE_FILENAME
    backup_directory = data_directory / "backups"
    existed_before_startup = database_path.exists() and database_path.stat().st_size > 0

    current_version = _read_schema_version(database_path)
    if current_version > CURRENT_SCHEMA_VERSION:
        raise StartupError(
            "This database was created by a newer version of IDink Tournament "
            "Manager. Install the latest version to continue."
        )

    try:
        backup_path = create_automatic_backup(database_path, backup_directory)
    except (OSError, sqlite3.Error) as error:
        raise StartupError(f"The startup backup could not be created: {error}") from error
    try:
        upgrade_database(database_path)
        final_version = _read_schema_version(database_path)
        if final_version != CURRENT_SCHEMA_VERSION:
            raise StartupError(
                "The database migration did not reach the version required by this app."
            )
    except Exception as error:
        try:
            if backup_path is not None:
                restore_backup(backup_path, database_path)
                recovery = f"Your previous data was restored from {backup_path.name}."
            elif not existed_before_startup:
                remove_database(database_path)
                recovery = "No previous database data was present."
            else:
                recovery = "A pre-update backup could not be created."
        except Exception as restore_error:
            raise StartupError(
                "The database update failed and automatic recovery also failed. "
                f"Keep the backup files and contact support. Details: {restore_error}"
            ) from restore_error
        raise StartupError(
            f"The database update failed. {recovery} Details: {error}"
        ) from error

    return database_path


def _read_schema_version(database_path: Path) -> int:
    if not database_path.exists() or database_path.stat().st_size == 0:
        return 0
    try:
        with sqlite3.connect(f"file:{database_path}?mode=ro", uri=True) as connection:
            exists = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'app_meta'"
            ).fetchone()
            if exists is None:
                has_tables = connection.execute(
                    "SELECT 1 FROM sqlite_master WHERE type = 'table' LIMIT 1"
                ).fetchone()
                if has_tables is None:
                    return 0
                raise StartupError(
                    "The database does not contain IDink Tournament metadata; "
                    "it was not changed."
                )
            row = connection.execute(
                "SELECT value FROM app_meta WHERE key = 'schema_version'"
            ).fetchone()
    except sqlite3.Error as error:
        raise StartupError(f"The database could not be checked: {error}") from error
    if row is None:
        raise StartupError(
            "The database schema version is missing; the database was not changed."
        )
    try:
        return int(row[0])
    except (TypeError, ValueError) as error:
        raise StartupError(
            "The database schema version is invalid; the database was not changed."
        ) from error
