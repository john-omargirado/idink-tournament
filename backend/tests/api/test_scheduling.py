import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient


def _lock_round_robin(client: TestClient, division_id: int) -> list[dict[str, object]]:
    response = client.post(f"/api/divisions/{division_id}/lock")
    assert response.status_code == 200, response.text
    return client.get(
        f"/api/divisions/{division_id}/matches",
        params={"stage": "pool", "status": "ready"},
    ).json()


def test_queue_assignment_start_and_court_unavailable_during_match(
    organizer_client: TestClient,
    tournament_builder,
) -> None:
    tournament_id, divisions = tournament_builder(
        "Court Board",
        [("Round Robin", "round_robin", 3)],
    )
    division_id = divisions["Round Robin"][0]
    matches = _lock_round_robin(organizer_client, division_id)
    assert matches

    assigned = organizer_client.post(
        f"/api/tournaments/{tournament_id}/queue/assign",
        json={"court_id": 1},
    )
    assert assigned.status_code == 200, assigned.text
    match_id = assigned.json()["id"]
    assert assigned.json()["court_id"] == 1
    started = organizer_client.post(
        f"/api/matches/{match_id}/start",
        json={"court_id": 1},
    )
    assert started.status_code == 200, started.text
    assert started.json()["status"] == "in_progress"

    unavailable = organizer_client.patch(
        "/api/courts/1",
        json={"is_available": False},
    )
    assert unavailable.status_code == 200, unavailable.text
    assert unavailable.json()["is_available"] is False

    status = organizer_client.get(
        f"/api/tournaments/{tournament_id}/courts/status"
    )
    assert status.status_code == 200, status.text
    court = next(item for item in status.json() if item["id"] == 1)
    assert court["state"] == "unavailable"
    assert court["match"]["id"] == match_id
    assert court["match"]["status"] == "in_progress"

    queue = organizer_client.get(f"/api/tournaments/{tournament_id}/queue")
    assert queue.status_code == 200, queue.text
    assert all(item["match"]["court_id"] != 1 for item in queue.json()["items"])

    estimate = organizer_client.get(
        f"/api/tournaments/{tournament_id}/schedule/estimate"
    )
    assert estimate.status_code == 200, estimate.text
    assert estimate.json()["available_courts"] == 2
    assert estimate.json()["estimated_finish_at"] is not None


def test_schedule_reads_are_public(
    organizer_client: TestClient,
    tournament_builder,
) -> None:
    tournament_id, divisions = tournament_builder(
        "Public Schedule",
        [("Round Robin", "round_robin", 2)],
    )
    division_id = divisions["Round Robin"][0]
    _lock_round_robin(organizer_client, division_id)
    organizer_client.headers.pop("Authorization")

    for path in (
        f"/api/tournaments/{tournament_id}/queue",
        f"/api/tournaments/{tournament_id}/courts/status",
        f"/api/tournaments/{tournament_id}/schedule/estimate",
    ):
        response = organizer_client.get(path)
        assert response.status_code == 200, response.text


def test_manual_court_override_can_move_a_ready_assignment(
    organizer_client: TestClient,
    tournament_builder,
) -> None:
    _tournament_id, divisions = tournament_builder(
        "Manual Court Override",
        [("Round Robin", "round_robin", 2)],
    )
    division_id = divisions["Round Robin"][0]
    matches = _lock_round_robin(organizer_client, division_id)
    match_id = matches[0]["id"]

    first_assignment = organizer_client.put(
        f"/api/matches/{match_id}/court",
        json={"court_id": 2},
    )
    assert first_assignment.status_code == 200, first_assignment.text
    assert first_assignment.json()["court_id"] == 2

    reassigned = organizer_client.put(
        f"/api/matches/{match_id}/court",
        json={"court_id": 3},
    )
    assert reassigned.status_code == 200, reassigned.text
    assert reassigned.json()["court_id"] == 3


def test_estimate_warns_after_closing_time_and_handles_no_available_courts(
    organizer_client: TestClient,
    tournament_builder,
) -> None:
    tournament_id, divisions = tournament_builder(
        "Closing Time Estimate",
        [("Round Robin", "round_robin", 2)],
    )
    division_id = divisions["Round Robin"][0]
    _lock_round_robin(organizer_client, division_id)
    update = organizer_client.patch(
        f"/api/tournaments/{tournament_id}",
        json={"closing_time": "00:00:00"},
    )
    assert update.status_code == 200, update.text

    estimate = organizer_client.get(
        f"/api/tournaments/{tournament_id}/schedule/estimate"
    )
    assert estimate.status_code == 200, estimate.text
    assert estimate.json()["estimated_finish_at"]
    assert estimate.json()["exceeds_closing_time"] is True

    for court_id in (1, 2, 3):
        response = organizer_client.patch(
            f"/api/courts/{court_id}",
            json={"is_available": False},
        )
        assert response.status_code == 200, response.text

    no_courts = organizer_client.get(
        f"/api/tournaments/{tournament_id}/schedule/estimate"
    )
    assert no_courts.status_code == 200, no_courts.text
    assert no_courts.json()["estimated_finish_at"] is None
    assert no_courts.json()["exceeds_closing_time"] is False


def test_cross_division_player_conflict_reports_player_and_availability(
    organizer_client: TestClient,
    tournament_builder,
    data_directory: Path,
) -> None:
    tournament_id, divisions = tournament_builder(
        "Overlapping Divisions",
        [
            ("First Division", "round_robin", 2),
            ("Second Division", "round_robin", 2),
        ],
    )
    first_division, first_entries = divisions["First Division"]
    second_division, second_entries = divisions["Second Division"]
    database_path = data_directory / "idink_tournament.db"
    with sqlite3.connect(database_path) as connection:
        shared_player_id = connection.execute(
            "SELECT player_id FROM entry_player "
            "WHERE entry_id=? AND slot=1",
            (first_entries[0],),
        ).fetchone()[0]
        connection.execute(
            "UPDATE entry_player SET player_id=? WHERE entry_id=? AND slot=1",
            (shared_player_id, second_entries[0]),
        )

    first_matches = _lock_round_robin(organizer_client, first_division)
    second_matches = _lock_round_robin(organizer_client, second_division)
    assert len(first_matches) == len(second_matches) == 1
    first_match = first_matches[0]
    started = organizer_client.post(
        f"/api/matches/{first_match['id']}/start",
        json={"court_id": 1},
    )
    assert started.status_code == 200, started.text

    queue = organizer_client.get(f"/api/tournaments/{tournament_id}/queue")
    second_item = next(
        item
        for item in queue.json()["items"]
        if item["match"]["id"] == second_matches[0]["id"]
    )
    assert second_item["waiting_reason"] == "player_busy"
    assert second_item["blocked_player_name"]
    assert second_item["available_at"]

    conflict = organizer_client.post(
        f"/api/matches/{second_matches[0]['id']}/start",
        json={"court_id": 2},
    )
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "player_unavailable"
    assert conflict.json()["error"]["details"]["player_id"] == shared_player_id
    assert conflict.json()["error"]["details"]["available_at"]
