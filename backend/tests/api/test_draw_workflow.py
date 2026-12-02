from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient


def _lock_draw(client: TestClient, division_id: int) -> None:
    started = client.post(f"/api/divisions/{division_id}/draw/start")
    assert started.status_code == 200, started.text
    revealed = client.post(f"/api/divisions/{division_id}/draw/reveal-all")
    assert revealed.status_code == 200, revealed.text
    locked = client.post(f"/api/divisions/{division_id}/lock")
    assert locked.status_code == 200, locked.text


def test_draw_reveals_one_step_and_read_routes_hide_unlocked_pools(
    organizer_client: TestClient,
    tournament_builder,
) -> None:
    _tournament_id, divisions = tournament_builder(
        "Hidden Draw",
        [("Seven Pair Pools", "pools_knockout", 7)],
    )
    division_id, entry_ids = divisions["Seven Pair Pools"]

    start = organizer_client.post(f"/api/divisions/{division_id}/draw/start")
    assert start.status_code == 200, start.text
    assert start.json()["revealed_count"] == 0
    assert start.json()["remaining_count"] == 7
    assert start.json()["pools"] == [
        {"pool_index": 0, "name": "Pool A", "size": 3, "entries": []},
        {"pool_index": 1, "name": "Pool B", "size": 2, "entries": []},
        {"pool_index": 2, "name": "Pool C", "size": 2, "entries": []},
    ]
    assert "sequence_json" not in start.text
    assert "entry_id" not in start.text

    reveal = organizer_client.post(
        f"/api/divisions/{division_id}/draw/reveal-next"
    )
    assert reveal.status_code == 200, reveal.text
    revealed_id = reveal.json()["entry"]["id"]
    assert revealed_id in entry_ids
    progress = organizer_client.get(f"/api/divisions/{division_id}/draw")
    assert progress.status_code == 200
    assert progress.json()["revealed_count"] == 1
    assert len(progress.json()["steps"]) == 1
    assert [
        entry["id"]
        for pool in progress.json()["pools"]
        for entry in pool["entries"]
    ] == [revealed_id]
    assert "sequence_json" not in progress.text

    for path in ("pools", "matches", "standings", "bracket"):
        response = organizer_client.get(f"/api/divisions/{division_id}/{path}")
        assert response.status_code == 200
        assert response.json() == []
        assert not any(str(entry_id) in response.text for entry_id in entry_ids)


def test_reveal_next_rejects_double_call_after_draw_is_complete(
    organizer_client: TestClient,
    tournament_builder,
) -> None:
    _tournament_id, divisions = tournament_builder(
        "Complete Draw",
        [("Six Pair Pools", "pools_knockout", 6)],
    )
    division_id, _entry_ids = divisions["Six Pair Pools"]
    started = organizer_client.post(f"/api/divisions/{division_id}/draw/start")
    assert started.status_code == 200
    revealed = organizer_client.post(f"/api/divisions/{division_id}/draw/reveal-all")
    assert revealed.status_code == 200

    duplicate = organizer_client.post(
        f"/api/divisions/{division_id}/draw/reveal-next"
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "draw_complete"


def test_concurrent_reveal_cannot_release_the_same_final_step(
    organizer_client: TestClient,
    tournament_builder,
    data_directory: Path,
) -> None:
    _tournament_id, divisions = tournament_builder(
        "Concurrent Reveal",
        [("Six Pair Pools", "pools_knockout", 6)],
    )
    division_id, _entry_ids = divisions["Six Pair Pools"]
    started = organizer_client.post(f"/api/divisions/{division_id}/draw/start")
    assert started.status_code == 200
    with sqlite3.connect(data_directory / "idink_tournament.db") as connection:
        connection.execute(
            "UPDATE draw_draft SET revealed_count=5 "
            "WHERE division_id=? AND status='in_progress'",
            (division_id,),
        )
        connection.commit()

    barrier = Barrier(2)

    def reveal():
        barrier.wait()
        return organizer_client.post(
            f"/api/divisions/{division_id}/draw/reveal-next"
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(lambda _index: reveal(), range(2)))

    assert sorted(response.status_code for response in responses) == [200, 409]
    rejected = next(response for response in responses if response.status_code == 409)
    assert rejected.json()["error"]["code"] in {"draw_changed", "draw_complete"}


def test_locked_late_entry_requires_confirmation_then_reopens_only_its_division(
    organizer_client: TestClient,
    tournament_builder,
) -> None:
    _tournament_id, divisions = tournament_builder(
        "Late Entry",
        [
            ("Pool Division", "pools_knockout", 6),
            ("Other Division", "round_robin", 2),
        ],
    )
    pool_id, _pool_entries = divisions["Pool Division"]
    other_id, other_entries = divisions["Other Division"]
    _lock_draw(organizer_client, pool_id)
    other_lock = organizer_client.post(f"/api/divisions/{other_id}/lock")
    assert other_lock.status_code == 200, other_lock.text
    other_pools_before = organizer_client.get(
        f"/api/divisions/{other_id}/pools"
    ).json()
    other_matches_before = organizer_client.get(
        f"/api/divisions/{other_id}/matches"
    ).json()

    players = []
    for index in range(2):
        created = organizer_client.post(
            "/api/players",
            json={
                "first_name": f"Late{index}",
                "last_name": f"Entry{index}",
                "gender": "male",
                "skill_level": "novice",
            },
        )
        players.append(created.json()["id"])
    no_confirmation = organizer_client.post(
        f"/api/divisions/{pool_id}/entries",
        json={"player_ids": players},
    )
    assert no_confirmation.status_code == 409
    assert no_confirmation.json()["error"]["code"] == "confirmation_required"

    added = organizer_client.post(
        f"/api/divisions/{pool_id}/entries",
        json={"player_ids": players, "confirm": True},
    )
    assert added.status_code == 201, added.text
    assert organizer_client.get(f"/api/divisions/{pool_id}/pools").json() == []
    assert organizer_client.get(f"/api/divisions/{pool_id}/matches").json() == []
    assert organizer_client.get(
        f"/api/divisions/{other_id}/pools"
    ).json() == other_pools_before
    assert organizer_client.get(
        f"/api/divisions/{other_id}/matches"
    ).json() == other_matches_before
    assert len(organizer_client.get(f"/api/divisions/{other_id}/entries").json()) == len(
        other_entries
    )
    draw = organizer_client.get(f"/api/divisions/{pool_id}/draw")
    assert draw.status_code == 404
    with sqlite3.connect(
        organizer_client.app.state.data_directory / "idink_tournament.db"
    ) as connection:
        actions = {
            row[0]
            for row in connection.execute(
                "SELECT action FROM audit_log WHERE tournament_id=?",
                (_tournament_id,),
            )
        }
    assert "draw_discarded" in actions
    assert "late_entry_added" in actions


def test_unlock_discards_locked_draw_before_any_match_starts(
    organizer_client: TestClient,
    tournament_builder,
) -> None:
    _tournament_id, divisions = tournament_builder(
        "Unlock Division",
        [("Pool Division", "pools_knockout", 6)],
    )
    division_id, _entries = divisions["Pool Division"]
    _lock_draw(organizer_client, division_id)

    missing_confirmation = organizer_client.post(
        f"/api/divisions/{division_id}/unlock",
        json={"confirm": False},
    )
    assert missing_confirmation.status_code == 409
    assert organizer_client.get(f"/api/divisions/{division_id}/pools").json()

    unlocked = organizer_client.post(
        f"/api/divisions/{division_id}/unlock",
        json={"confirm": True},
    )
    assert unlocked.status_code == 204
    assert organizer_client.get(f"/api/divisions/{division_id}/pools").json() == []
    assert organizer_client.get(f"/api/divisions/{division_id}/matches").json() == []
    assert organizer_client.get(f"/api/divisions/{division_id}/draw").status_code == 404


def test_adjust_and_restart_draw_keeps_members_valid_and_hides_new_sequence(
    organizer_client: TestClient,
    tournament_builder,
    data_directory: Path,
) -> None:
    _tournament_id, divisions = tournament_builder(
        "Adjusted Draw",
        [("Six Pair Pools", "pools_knockout", 6)],
    )
    division_id, entry_ids = divisions["Six Pair Pools"]
    started = organizer_client.post(f"/api/divisions/{division_id}/draw/start")
    assert started.status_code == 200
    old_draft_id = started.json()["draft_id"]
    assert organizer_client.post(
        f"/api/divisions/{division_id}/draw/reveal-all"
    ).status_code == 200

    adjusted_pools = [entry_ids[:2], entry_ids[2:4], entry_ids[4:]]
    adjusted = organizer_client.put(
        f"/api/divisions/{division_id}/draw/adjust",
        json={"pools": adjusted_pools},
    )
    assert adjusted.status_code == 200, adjusted.text
    assert [
        [entry["id"] for entry in pool["entries"]]
        for pool in adjusted.json()["pools"]
    ] == adjusted_pools

    restarted = organizer_client.post(
        f"/api/divisions/{division_id}/draw/restart",
        json={"confirm": True},
    )
    assert restarted.status_code == 200, restarted.text
    assert restarted.json()["draft_id"] != old_draft_id
    assert restarted.json()["revealed_count"] == 0
    assert restarted.json()["pools"] == [
        {"pool_index": index, "name": f"Pool {chr(ord('A') + index)}", "size": 2, "entries": []}
        for index in range(3)
    ]
    assert "sequence_json" not in restarted.text
    with sqlite3.connect(data_directory / "idink_tournament.db") as connection:
        old_status = connection.execute(
            "SELECT status FROM draw_draft WHERE id=?",
            (old_draft_id,),
        ).fetchone()[0]
    assert old_status == "discarded"


def test_late_entry_is_rejected_after_a_match_is_scored(
    organizer_client: TestClient,
    tournament_builder,
) -> None:
    _tournament_id, divisions = tournament_builder(
        "Scored Late Entry",
        [("Scored Division", "pools_knockout", 6)],
    )
    division_id, _entry_ids = divisions["Scored Division"]
    _lock_draw(organizer_client, division_id)
    match = organizer_client.get(
        f"/api/divisions/{division_id}/matches",
        params={"status": "ready"},
    ).json()[0]
    scored = organizer_client.post(
        f"/api/matches/{match['id']}/score",
        json={"games": [{"a": 11, "b": 0}]},
    )
    assert scored.status_code == 200, scored.text

    players = []
    for index in range(2):
        created = organizer_client.post(
            "/api/players",
            json={
                "first_name": f"Late{index}",
                "last_name": f"Scored{index}",
                "gender": "male",
                "skill_level": "novice",
            },
        )
        players.append(created.json()["id"])
    rejected = organizer_client.post(
        f"/api/divisions/{division_id}/entries",
        json={"player_ids": players, "confirm": True},
    )
    assert rejected.status_code == 409
    assert rejected.json()["error"]["message"]
