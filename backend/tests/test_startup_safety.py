import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

import backend.app.startup as startup
from backend.app.config import CURRENT_SCHEMA_VERSION, StartupError
from backend.app.database import create_database_engine
from backend.app.services.backup_service import create_automatic_backup
from backend.app.startup import DATABASE_FILENAME, initialize_database


def test_fresh_start_creates_database_in_wal_mode(data_directory: Path) -> None:
    database_path = initialize_database(data_directory)

    engine = create_database_engine(database_path)
    with engine.connect() as connection:
        tables = {
            row[0]
            for row in connection.exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        journal_mode = connection.exec_driver_sql("PRAGMA journal_mode").scalar_one()
        foreign_keys = connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one()
    engine.dispose()

    assert {
        "app_meta",
        "setting",
        "alembic_version",
        "player",
        "skill_level",
        "tournament",
        "court",
        "division",
        "division_round_rule",
        "entry",
        "entry_player",
        "pool",
        "pool_entry",
        "draw_draft",
        "match",
        "game",
        "audit_log",
    } == tables
    assert journal_mode.lower() == "wal"
    assert foreign_keys == 1


def test_startup_creates_backup_and_keeps_previous_setting(data_directory: Path) -> None:
    database_path = initialize_database(data_directory)
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            "INSERT INTO setting (key, value) VALUES ('venue_name', 'IDink')"
        )

    initialize_database(data_directory)

    backups = list((data_directory / "backups").glob("auto_*.sqlite3"))
    with sqlite3.connect(database_path) as connection:
        setting = connection.execute(
            "SELECT value FROM setting WHERE key = 'venue_name'"
        ).fetchone()[0]

    assert len(backups) == 1
    assert setting == "IDink"


def test_newer_database_is_rejected_without_backup(data_directory: Path) -> None:
    database_path = initialize_database(data_directory)
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            "UPDATE app_meta SET value = ? WHERE key = 'schema_version'",
            (str(CURRENT_SCHEMA_VERSION + 1),),
        )

    with pytest.raises(StartupError, match="newer version"):
        initialize_database(data_directory)

    assert not (data_directory / "backups").exists()
    with sqlite3.connect(database_path) as connection:
        version = connection.execute(
            "SELECT value FROM app_meta WHERE key='schema_version'"
        ).fetchone()[0]
    assert version == str(CURRENT_SCHEMA_VERSION + 1)


def test_failed_migration_restores_startup_backup(
    data_directory: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database_path = initialize_database(data_directory)
    with closing(sqlite3.connect(database_path)) as connection:
        connection.execute(
            "INSERT INTO setting (key, value) VALUES ('venue_name', 'IDink')"
        )
        connection.commit()

    def fail_after_corrupting_data(path: Path) -> None:
        connection = sqlite3.connect(path)
        try:
            connection.execute(
                "UPDATE setting SET value='changed' WHERE key='venue_name'"
            )
            connection.commit()
        finally:
            connection.close()
        raise RuntimeError("simulated migration error")

    monkeypatch.setattr(startup, "upgrade_database", fail_after_corrupting_data)
    with pytest.raises(StartupError, match="previous data was restored"):
        initialize_database(data_directory)

    with sqlite3.connect(database_path) as connection:
        setting = connection.execute(
            "SELECT value FROM setting WHERE key='venue_name'"
        ).fetchone()[0]
    assert setting == "IDink"
    assert (data_directory / "backups").is_dir()


def test_automatic_backups_keep_only_twenty(tmp_path: Path) -> None:
    database_path = tmp_path / DATABASE_FILENAME
    with sqlite3.connect(database_path) as connection:
        connection.execute("CREATE TABLE sample (value TEXT)")
    backup_directory = tmp_path / "backups"
    backup_directory.mkdir()
    for number in range(21):
        (backup_directory / f"auto_20260101T000000{number:06d}Z.sqlite3").touch()

    create_automatic_backup(database_path, backup_directory)

    assert len(list(backup_directory.glob("auto_*.sqlite3"))) == 20
