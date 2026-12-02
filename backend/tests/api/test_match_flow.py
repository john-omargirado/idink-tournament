import sqlite3
import subprocess
import sys
import textwrap
from pathlib import Path

from fastapi.testclient import TestClient


class CommitCheckingPublisher:
    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path
        self.events: list[tuple[str, dict[str, object]]] = []

    def publish(self, event: str, payload: dict[str, object]) -> None:
        with sqlite3.connect(self.database_path) as connection:
            if event == "match_updated" and "match_id" in payload:
                status = connection.execute(
                    "SELECT status FROM 'match' WHERE id=?",
                    (payload["match_id"],),
                ).fetchone()[0]
                assert status in {"completed", "forfeited"}
        self.events.append((event, payload))


def _lock_draw(client: TestClient, division_id: int) -> None:
    start = client.post(f"/api/divisions/{division_id}/draw/start")
    assert start.status_code == 200, start.text
    reveal = client.post(f"/api/divisions/{division_id}/draw/reveal-all")
    assert reveal.status_code == 200, reveal.text
    lock = client.post(f"/api/divisions/{division_id}/lock")
    assert lock.status_code == 200, lock.text


def _score_match(client: TestClient, match_id: int, a: int = 11, b: int = 0):
    response = client.post(
        f"/api/matches/{match_id}/score",
        json={"games": [{"a": a, "b": b}]},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_full_pool_and_round_robin_divisions_reach_champions(
    organizer_client: TestClient,
    tournament_builder,
    data_directory: Path,
) -> None:
    tournament_id, divisions = tournament_builder(
        "Two Format Open",
        [
            ("Seven Pair Pools", "pools_knockout", 7),
            ("Five Pair Round Robin", "round_robin", 5),
        ],
    )
    pool_division_id, _pool_entries = divisions["Seven Pair Pools"]
    rr_division_id, _rr_entries = divisions["Five Pair Round Robin"]
    publisher = CommitCheckingPublisher(data_directory / "idink_tournament.db")
    organizer_client.app.state.event_publisher = publisher

    _lock_draw(organizer_client, pool_division_id)
    _lock_rr = organizer_client.post(f"/api/divisions/{rr_division_id}/lock")
    assert _lock_rr.status_code == 200, _lock_rr.text

    pool_matches = organizer_client.get(
        f"/api/divisions/{pool_division_id}/matches",
        params={"stage": "pool"},
    ).json()
    assert len(pool_matches) == 5
    assert all(match["ready_at"] for match in pool_matches)
    assert [len(pool["entries"]) for pool in organizer_client.get(
        f"/api/divisions/{pool_division_id}/pools"
    ).json()] == [3, 2, 2]

    _score_match(organizer_client, pool_matches[0]["id"], 11, 0)
    for match in pool_matches[1:]:
        _score_match(organizer_client, match["id"], 11, 9)

    assert len(
        organizer_client.get(
            f"/api/divisions/{pool_division_id}/standings"
        ).json()
    ) == 7
    generated = organizer_client.post(
        f"/api/divisions/{pool_division_id}/knockout/generate"
    )
    assert generated.status_code == 200, generated.text
    bracket = generated.json()
    first_round = [match for match in bracket if match["round_number"] == 1]
    assert sum(match["is_bye"] for match in first_round) == 2
    ready_first_round = [match for match in first_round if match["status"] == "ready"]
    assert len(ready_first_round) == 2

    first = ready_first_round[0]
    downstream = [
        match
        for match in bracket
        if match["source_a_match_id"] == first["id"]
        or match["source_b_match_id"] == first["id"]
    ]
    assert downstream
    first_result = _score_match(organizer_client, first["id"], 11, 0)
    preview = organizer_client.post(
        f"/api/matches/{first['id']}/edit-score/preview",
        json={"games": [{"a": 0, "b": 11}]},
    )
    assert preview.status_code == 200, preview.text
    assert {match["id"] for match in preview.json()["affected_matches"]} == {
        match["id"] for match in downstream
    }
    unconfirmed = organizer_client.put(
        f"/api/matches/{first['id']}/score",
        json={"games": [{"a": 0, "b": 11}]},
    )
    assert unconfirmed.status_code == 409
    assert unconfirmed.json()["error"]["code"] == "confirmation_required"
    edited = organizer_client.put(
        f"/api/matches/{first['id']}/score",
        json={
            "games": [{"a": 0, "b": 11}],
            "confirm_recompute": True,
        },
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["winner_entry_id"] == first_result["entry_b_id"]

    while True:
        ready = organizer_client.get(
            f"/api/divisions/{pool_division_id}/matches",
            params={"stage": "knockout", "status": "ready"},
        ).json()
        if not ready:
            break
        match = ready[0]
        games = [{"a": 11, "b": 0}]
        if match["round_number"] == max(
            row["round_number"]
            for row in organizer_client.get(
                f"/api/divisions/{pool_division_id}/bracket"
            ).json()
            if row["stage"] == "knockout"
        ):
            games.append({"a": 11, "b": 0})
        response = organizer_client.post(
            f"/api/matches/{match['id']}/score",
            json={"games": games},
        )
        assert response.status_code == 200, response.text
    final_bracket = organizer_client.get(
        f"/api/divisions/{pool_division_id}/bracket"
    ).json()
    knockout_finals = [
        match
        for match in final_bracket
        if match["stage"] == "knockout"
        and match["round_number"]
        == max(
            row["round_number"]
            for row in final_bracket
            if row["stage"] == "knockout"
        )
    ]
    assert len(knockout_finals) == 1
    assert knockout_finals[0]["winner_entry_id"] is not None

    rr_matches = organizer_client.get(
        f"/api/divisions/{rr_division_id}/matches",
        params={"stage": "pool"},
    ).json()
    assert len(rr_matches) == 10
    forfeited = organizer_client.post(
        f"/api/matches/{rr_matches[0]['id']}/forfeit",
        json={"forfeit_by_entry_id": rr_matches[0]["entry_a_id"]},
    )
    assert forfeited.status_code == 200, forfeited.text
    for match in rr_matches[1:]:
        _score_match(organizer_client, match["id"], 11, 7)
    standings = organizer_client.get(
        f"/api/divisions/{rr_division_id}/standings"
    ).json()
    assert len(standings) == 5
    assert standings[0]["wins"] >= standings[1]["wins"]
    assert organizer_client.get(
        f"/api/tournaments/{tournament_id}/audit"
    ).status_code == 200
    audit_actions = {
        row["action"]
        for row in organizer_client.get(
            f"/api/tournaments/{tournament_id}/audit"
        ).json()
    }
    assert {
        "draw_started",
        "division_locked",
        "score_entered",
        "score_edited",
        "forfeit",
        "knockout_generated",
    } <= audit_actions
    assert any(event == "match_updated" for event, _payload in publisher.events)


def test_score_entry_is_allowed_on_ready_match(
    organizer_client: TestClient,
    tournament_builder,
) -> None:
    _tournament_id, divisions = tournament_builder(
        "Ready Score",
        [("Two Pair Round Robin", "round_robin", 2)],
    )
    division_id, _entries = divisions["Two Pair Round Robin"]
    locked = organizer_client.post(f"/api/divisions/{division_id}/lock")
    assert locked.status_code == 200
    match = organizer_client.get(
        f"/api/divisions/{division_id}/matches"
    ).json()[0]
    assert match["status"] == "ready"

    scored = _score_match(organizer_client, match["id"])
    assert scored["status"] == "completed"


def test_withdrawal_forfeits_unplayed_matches_for_opponents(
    organizer_client: TestClient,
    tournament_builder,
) -> None:
    _tournament_id, divisions = tournament_builder(
        "Withdrawal",
        [("Three Pair Round Robin", "round_robin", 3)],
    )
    division_id, entry_ids = divisions["Three Pair Round Robin"]
    assert organizer_client.post(f"/api/divisions/{division_id}/lock").status_code == 200

    withdrawn = organizer_client.post(f"/api/entries/{entry_ids[0]}/withdraw")
    assert withdrawn.status_code == 204
    matches = organizer_client.get(
        f"/api/divisions/{division_id}/matches"
    ).json()
    related = [
        match
        for match in matches
        if entry_ids[0] in {match["entry_a_id"], match["entry_b_id"]}
    ]
    assert len(related) == 2
    assert all(match["status"] == "forfeited" for match in related)
    assert all(
        match["forfeit_by_entry_id"] == entry_ids[0]
        for match in related
    )
    assert all(match["games"][-1]["is_forfeit"] for match in related)


def test_withdrawn_pair_does_not_advance_from_its_pool(
    organizer_client: TestClient,
    tournament_builder,
) -> None:
    _tournament_id, divisions = tournament_builder(
        "Withdrawn Seed",
        [("Six Pair Pools", "pools_knockout", 6)],
    )
    division_id, entry_ids = divisions["Six Pair Pools"]
    _lock_draw(organizer_client, division_id)
    withdrawn_id = entry_ids[0]
    assert organizer_client.post(
        f"/api/entries/{withdrawn_id}/withdraw"
    ).status_code == 204
    ready_pool_matches = organizer_client.get(
        f"/api/divisions/{division_id}/matches",
        params={"stage": "pool", "status": "ready"},
    ).json()
    for match in ready_pool_matches:
        _score_match(organizer_client, match["id"])

    generated = organizer_client.post(
        f"/api/divisions/{division_id}/knockout/generate"
    )
    assert generated.status_code == 200, generated.text
    scheduled = {
        entry_id
        for match in generated.json()
        if match["round_number"] == 1
        for entry_id in (match["entry_a_id"], match["entry_b_id"])
        if entry_id is not None
    }
    assert withdrawn_id not in scheduled
    assert len(scheduled) == 5


def test_retirement_preserves_completed_games_and_adds_forfeit_game(
    organizer_client: TestClient,
    tournament_builder,
) -> None:
    _tournament_id, divisions = tournament_builder(
        "Retirement",
        [("Two Pair Round Robin", "round_robin", 2)],
    )
    division_id, entry_ids = divisions["Two Pair Round Robin"]
    updated = organizer_client.patch(
        f"/api/divisions/{division_id}",
        json={"best_of": 3},
    )
    assert updated.status_code == 200
    assert organizer_client.post(f"/api/divisions/{division_id}/lock").status_code == 200
    match = organizer_client.get(
        f"/api/divisions/{division_id}/matches"
    ).json()[0]

    retired = organizer_client.post(
        f"/api/matches/{match['id']}/retire",
        json={
            "retiring_entry_id": entry_ids[0],
            "games": [{"a": 11, "b": 5}],
        },
    )
    assert retired.status_code == 200, retired.text
    result = retired.json()
    assert result["status"] == "forfeited"
    assert result["winner_entry_id"] == entry_ids[1]
    assert result["forfeit_by_entry_id"] == entry_ids[0]
    assert result["games"] == [
        {"game_number": 1, "a": 11, "b": 5, "is_forfeit": False},
        {"game_number": 2, "a": 0, "b": 11, "is_forfeit": True},
    ]


def test_process_exit_preserves_committed_match_result(
    data_directory: Path,
    organizer_client: TestClient,
    tournament_builder,
) -> None:
    _tournament_id, divisions = tournament_builder(
        "Committed Result",
        [("Two Pair Round Robin", "round_robin", 2)],
    )
    division_id, _entries = divisions["Two Pair Round Robin"]
    assert organizer_client.post(f"/api/divisions/{division_id}/lock").status_code == 200
    match = organizer_client.get(f"/api/divisions/{division_id}/matches").json()[0]
    _score_match(organizer_client, match["id"])

    database_path = data_directory / "idink_tournament.db"
    child_script = textwrap.dedent(
        """
        import os
        import sqlite3
        import sys

        with sqlite3.connect(sys.argv[1]) as connection:
            connection.execute(
                "INSERT INTO audit_log (occurred_at, action, entity_type, entity_id, "
                "tournament_id, before_json, after_json, note) "
                "VALUES ('now', 'committed_before_exit', 'match', 1, 1, NULL, '{}', NULL)"
            )
            connection.commit()
            connection.execute(
                "INSERT INTO audit_log (occurred_at, action, entity_type, entity_id, "
                "tournament_id, before_json, after_json, note) "
                "VALUES ('now', 'uncommitted_at_exit', 'match', 1, 1, NULL, '{}', NULL)"
            )
            os._exit(17)
        """
    )
    child = subprocess.run(
        [sys.executable, "-c", child_script, str(database_path)],
        check=False,
        capture_output=True,
        text=True,
    )
    assert child.returncode == 17
    with sqlite3.connect(database_path) as connection:
        committed = connection.execute(
            "SELECT count(*) FROM audit_log WHERE action='committed_before_exit'"
        ).fetchone()[0]
        uncommitted = connection.execute(
            "SELECT count(*) FROM audit_log WHERE action='uncommitted_at_exit'"
        ).fetchone()[0]
        result = connection.execute(
            "SELECT status FROM 'match' WHERE id=?",
            (match["id"],),
        ).fetchone()[0]
        integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
    assert committed == 1
    assert uncommitted == 0
    assert result == "completed"
    assert integrity == "ok"
