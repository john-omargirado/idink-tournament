import sqlite3
from pathlib import Path

from backend.app.config import CURRENT_SCHEMA_VERSION
from backend.app.migrations.runner import upgrade_database


FIXTURE_PATH = Path(__file__).parents[1] / "fixtures" / "v0.1.0_0002.sqlite3"
EXPECTED_TABLES = {
    "alembic_version",
    "app_meta",
    "audit_log",
    "court",
    "division",
    "division_round_rule",
    "entry",
    "entry_player",
    "player",
    "setting",
    "skill_level",
    "tournament",
}


def test_previous_release_fixture_upgrades_to_schema_three(tmp_path: Path) -> None:
    database_path = tmp_path / "upgrade.sqlite3"
    database_path.write_bytes(FIXTURE_PATH.read_bytes())

    upgrade_database(database_path)

    with sqlite3.connect(database_path) as connection:
        version = connection.execute(
            "SELECT value FROM app_meta WHERE key='schema_version'"
        ).fetchone()[0]
        setting = connection.execute(
            "SELECT value FROM setting WHERE key='fixture_setting'"
        ).fetchone()[0]
        migration = connection.execute(
            "SELECT version_num FROM alembic_version"
        ).fetchone()[0]
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        levels = connection.execute(
            "SELECT key, sort_order FROM skill_level ORDER BY sort_order"
        ).fetchall()

    assert version == str(CURRENT_SCHEMA_VERSION)
    assert setting == "survives-upgrade"
    assert migration == "0003_setup"
    assert tables == EXPECTED_TABLES
    assert [key for key, _order in levels] == [
        "beginner",
        "novice",
        "low_intermediate",
        "intermediate",
        "advanced",
    ]
