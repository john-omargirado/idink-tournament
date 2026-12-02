import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select

from backend.app.database import create_database_engine, create_session_factory
from backend.app.models.tournament import Tournament
from backend.app.startup import initialize_database
from backend.app.services.snapshot_service import snapshot_if_tournament_in_progress


def test_snapshot_is_a_valid_sqlite_backup_only_while_tournament_in_progress(
    data_directory: Path,
) -> None:
    database_path = initialize_database(data_directory)
    engine = create_database_engine(database_path)
    session_factory = create_session_factory(engine)
    with session_factory() as session:
        tournament = Tournament(
            name="Snapshot Open",
            start_date=None,
            end_date=None,
            status="draft",
            is_active=False,
            rest_minutes=10,
            match_minutes=20,
            changeover_minutes=3,
            closing_time=None,
            created_at="2026-01-01T00:00:00+00:00",
            updated_at="2026-01-01T00:00:00+00:00",
        )
        session.add(tournament)
        session.commit()

    assert snapshot_if_tournament_in_progress(
        session_factory,
        data_directory,
    ) is None

    with session_factory() as session:
        tournament = session.scalar(
            select(Tournament).where(Tournament.name == "Snapshot Open")
        )
        assert tournament is not None
        tournament.status = "in_progress"
        session.commit()

    snapshot = snapshot_if_tournament_in_progress(
        session_factory,
        data_directory,
        now=datetime(2026, 5, 1, tzinfo=timezone.utc),
    )
    assert snapshot is not None
    with sqlite3.connect(snapshot) as connection:
        version = connection.execute(
            "SELECT value FROM app_meta WHERE key='schema_version'"
        ).fetchone()[0]
        tournament_status = connection.execute(
            "SELECT status FROM tournament WHERE name='Snapshot Open'"
        ).fetchone()[0]
        integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
    assert version == "4"
    assert tournament_status == "in_progress"
    assert integrity == "ok"
    engine.dispose()
