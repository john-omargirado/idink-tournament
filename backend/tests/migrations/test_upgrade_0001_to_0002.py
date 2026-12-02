import sqlite3
from pathlib import Path

from backend.app.migrations.runner import upgrade_database


FIXTURE_PATH = Path(__file__).parents[1] / "fixtures" / "v0.1.0_0001.sqlite3"


def test_fixture_upgrades_to_current_schema(tmp_path: Path) -> None:
    database_path = tmp_path / "upgrade.sqlite3"
    database_path.write_bytes(FIXTURE_PATH.read_bytes())

    upgrade_database(database_path, "0002_dummy")

    with sqlite3.connect(database_path) as connection:
        version = connection.execute(
            "SELECT value FROM app_meta WHERE key = 'schema_version'"
        ).fetchone()[0]
        setting = connection.execute(
            "SELECT value FROM setting WHERE key = 'fixture_setting'"
        ).fetchone()[0]
        migration = connection.execute(
            "SELECT version_num FROM alembic_version"
        ).fetchone()[0]

    assert version == "2"
    assert setting == "survives-upgrade"
    assert migration == "0002_dummy"
