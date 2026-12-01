import sqlite3
from pathlib import Path

from backend.app.migrations.runner import upgrade_database


def test_initial_migration_creates_only_milestone_one_tables(tmp_path: Path) -> None:
    database_path = tmp_path / "initial.sqlite3"

    upgrade_database(database_path, "0001_initial")

    with sqlite3.connect(database_path) as connection:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        version = connection.execute(
            "SELECT value FROM app_meta WHERE key='schema_version'"
        ).fetchone()[0]

    assert tables == {"app_meta", "setting", "alembic_version"}
    assert version == "1"
