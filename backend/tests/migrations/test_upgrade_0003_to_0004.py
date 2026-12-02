import sqlite3
from pathlib import Path

from backend.app.config import CURRENT_SCHEMA_VERSION
from backend.app.migrations.runner import upgrade_database


FIXTURE_PATH = Path(__file__).parents[1] / "fixtures" / "v0.1.0_0003.sqlite3"
EXPECTED_NEW_TABLES = {"pool", "pool_entry", "draw_draft", "match", "game"}


def test_previous_schema_fixture_upgrades_to_match_flow(tmp_path: Path) -> None:
    database_path = tmp_path / "upgrade.sqlite3"
    database_path.write_bytes(FIXTURE_PATH.read_bytes())

    upgrade_database(database_path)

    with sqlite3.connect(database_path) as connection:
        version = connection.execute(
            "SELECT value FROM app_meta WHERE key='schema_version'"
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
        fixture_rows = (
            connection.execute(
                "SELECT name, status FROM tournament WHERE id=1"
            ).fetchone(),
            connection.execute(
                "SELECT name, format FROM division WHERE id=1"
            ).fetchone(),
            connection.execute(
                "SELECT display_name FROM entry WHERE id=1"
            ).fetchone(),
            connection.execute(
                "SELECT action FROM audit_log WHERE action='fixture_setup'"
            ).fetchone(),
            connection.execute(
                "SELECT value FROM setting WHERE key='fixture_setting'"
            ).fetchone(),
        )
        integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]

    assert version == str(CURRENT_SCHEMA_VERSION)
    assert migration == "0004_match_flow"
    assert EXPECTED_NEW_TABLES <= tables
    assert fixture_rows == (
        ("Fixture Open", "draft"),
        ("Novice Men", "round_robin"),
        ("Fixture A / Fixture B",),
        ("fixture_setup",),
        ("survives-upgrade",),
    )
    assert integrity == "ok"
