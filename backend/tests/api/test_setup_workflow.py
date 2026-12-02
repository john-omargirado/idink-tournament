import json
import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient


def create_player(client: TestClient, first: str, last: str, gender: str = "male") -> int:
    response = client.post(
        "/api/players",
        json={
            "first_name": first,
            "last_name": last,
            "gender": gender,
            "skill_level": "novice",
            "phone": "555-0100",
            "birth_year": 1990,
            "notes": "private note",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_roster_tournament_division_and_pair_setup(organizer_client: TestClient) -> None:
    client = organizer_client
    settings = client.put(
        "/api/system/settings",
        json={"default_rest_minutes": 15, "venue_name": "IDink"},
    )
    assert settings.status_code == 200
    assert settings.json()["default_rest_minutes"] == 15

    player_a = create_player(client, "Alex", "Santos")
    player_b = create_player(client, "Jamie", "Reyes", "female")
    player_c = create_player(client, "Taylor", "Cruz")
    player_d = create_player(client, "Jordan", "Garcia", "female")
    player_e = create_player(client, "Casey", "Lee")
    player_f = create_player(client, "Riley", "Park", "female")

    search = client.get("/api/players?q=Alex&gender=male")
    assert search.status_code == 200
    assert search.json()["total"] == 1
    assert search.json()["items"][0]["phone"] == "555-0100"

    tournament_response = client.post(
        "/api/tournaments",
        json={"name": "Summer Open", "start_date": "2026-07-01"},
    )
    assert tournament_response.status_code == 201, tournament_response.text
    tournament = tournament_response.json()
    tournament_id = tournament["id"]
    assert tournament["rest_minutes"] == 15
    courts = client.get(f"/api/tournaments/{tournament_id}/courts").json()
    assert [court["name"] for court in courts] == ["Court 1", "Court 2", "Court 3"]
    courts = client.put(
        f"/api/tournaments/{tournament_id}/courts",
        json={
            "courts": [
                {"name": "North Court", "is_available": True},
                {"name": "Center Court", "is_available": False},
            ]
        },
    ).json()
    assert [court["name"] for court in courts] == ["North Court", "Center Court"]
    assert courts[1]["is_available"] is False
    changed_tournament = client.patch(
        f"/api/tournaments/{tournament_id}",
        json={
            "name": "Summer Open Updated",
            "end_date": "2026-07-02",
            "match_minutes": 25,
            "closing_time": "18:00",
        },
    )
    assert changed_tournament.status_code == 200
    assert changed_tournament.json()["name"] == "Summer Open Updated"
    assert changed_tournament.json()["match_minutes"] == 25

    division_response = client.post(
        f"/api/tournaments/{tournament_id}/divisions",
        json={
            "name": "Novice Mixed",
            "gender_group": "mixed",
            "skill_level": "novice",
            "format": "round_robin",
            "priority": 1,
        },
    )
    assert division_response.status_code == 201, division_response.text
    division_id = division_response.json()["id"]
    assert client.get(
        f"/api/divisions/{division_id}/format-suggestion"
    ).json()["can_run"] is False

    pair_response = client.post(
        f"/api/divisions/{division_id}/entries",
        json={"player_ids": [player_a, player_b]},
    )
    assert pair_response.status_code == 201, pair_response.text
    entry_id = pair_response.json()["id"]
    assert len(pair_response.json()["players"]) == 2
    assert client.get(
        f"/api/divisions/{division_id}/format-suggestion"
    ).json()["format"] is None
    second_pair = client.post(
        f"/api/divisions/{division_id}/entries",
        json={"player_ids": [player_e, player_f]},
    )
    assert second_pair.status_code == 201
    suggestion = client.get(
        f"/api/divisions/{division_id}/format-suggestion"
    ).json()
    assert suggestion["can_run"] is True
    assert suggestion["format"] == "round_robin"
    updated_division = client.patch(
        f"/api/divisions/{division_id}",
        json={
            "name": "Novice Mixed Open",
            "age_min": 18,
            "age_max": 45,
            "priority": 3,
            "advance_per_pool": 1,
            "third_place_match": True,
            "points_to_win": 15,
            "win_by": 1,
            "best_of": 3,
            "diff_cap": 7,
            "forfeit_score_winner": 15,
            "forfeit_score_loser": 0,
        },
    )
    assert updated_division.status_code == 200, updated_division.text
    assert updated_division.json()["forfeit_score_winner"] == 15
    assert updated_division.json()["diff_cap"] == 7

    duplicate_player = client.post(
        f"/api/divisions/{division_id}/entries",
        json={"player_ids": [player_a, player_c]},
    )
    assert duplicate_player.status_code == 409
    assert duplicate_player.json()["error"]["code"] == "player_already_entered"

    pair_update = client.patch(f"/api/entries/{entry_id}", json={"paid": True})
    assert pair_update.status_code == 200
    assert pair_update.json()["paid"] is True
    replaced = client.post(
        f"/api/entries/{entry_id}/replace-player",
        json={"player_id": player_c, "slot": 2},
    )
    assert replaced.status_code == 200, replaced.text
    assert [player["id"] for player in replaced.json()["players"]] == [
        player_a,
        player_c,
    ]

    second_division = client.post(
        f"/api/tournaments/{tournament_id}/divisions",
        json={
            "name": "Novice Women",
            "gender_group": "women",
            "skill_level": "novice",
            "format": "round_robin",
            "priority": 2,
        },
    ).json()
    cross_division_pair = client.post(
        f"/api/divisions/{second_division['id']}/entries",
        json={"player_ids": [player_a, player_d]},
    )
    assert cross_division_pair.status_code == 201

    rules = client.put(
        f"/api/divisions/{division_id}/round-rules",
        json={
            "rules": [
                {
                    "stage": "knockout",
                    "round_number": None,
                    "is_final": True,
                    "points_to_win": 11,
                    "win_by": 2,
                    "best_of": 3,
                }
            ]
        },
    )
    assert rules.status_code == 200, rules.text
    assert rules.json()[0]["best_of"] == 3

    duplicate_tournament = client.post(
        f"/api/tournaments/{tournament_id}/duplicate"
    )
    assert duplicate_tournament.status_code == 201, duplicate_tournament.text
    duplicated_id = duplicate_tournament.json()["id"]
    duplicated_divisions = client.get(
        f"/api/tournaments/{duplicated_id}/divisions"
    ).json()
    assert len(duplicated_divisions) == 2
    copied_division = next(
        division
        for division in duplicated_divisions
        if division["name"] == "Novice Mixed Open"
    )
    assert client.get(
        f"/api/divisions/{copied_division['id']}/entries"
    ).json() == []
    copied_courts = client.get(f"/api/tournaments/{duplicated_id}/courts").json()
    assert [
        (court["name"], court["is_available"]) for court in copied_courts
    ] == [("North Court", True), ("Center Court", False)]
    assert all(court["tournament_id"] == duplicated_id for court in copied_courts)
    duplicated_rules = client.get(
        f"/api/divisions/{copied_division['id']}/round-rules"
    ).json()
    assert duplicated_rules[0]["best_of"] == 3

    activated = client.post(f"/api/tournaments/{tournament_id}/activate")
    assert activated.status_code == 200
    conflict = client.post(f"/api/tournaments/{duplicated_id}/activate")
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "active_tournament_exists"

    division_delete = client.delete(f"/api/divisions/{division_id}")
    assert division_delete.status_code == 409
    assert client.delete(f"/api/entries/{entry_id}").status_code == 204
    assert client.delete(f"/api/entries/{second_pair.json()['id']}").status_code == 204
    assert client.delete(f"/api/divisions/{division_id}").status_code == 204


def test_player_update_and_anonymization_are_idempotent(
    organizer_client: TestClient,
) -> None:
    client = organizer_client
    player_id = create_player(client, "Alex", "Santos")

    updated = client.patch(
        f"/api/players/{player_id}",
        json={"nickname": "Ace", "phone": "555-0101"},
    )
    assert updated.status_code == 200
    assert updated.json()["nickname"] == "Ace"
    assert updated.json()["phone"] == "555-0101"
    invalid = client.patch(
        f"/api/players/{player_id}",
        json={"first_name": None},
    )
    assert invalid.status_code == 422
    assert client.delete(f"/api/players/{player_id}").status_code == 200
    repeated = client.delete(f"/api/players/{player_id}")
    assert repeated.status_code == 200
    assert client.patch(
        f"/api/players/{player_id}", json={"nickname": "Cannot edit"}
    ).status_code == 409


def test_csv_preview_flags_invalid_and_duplicate_rows(organizer_client: TestClient) -> None:
    client = organizer_client
    existing_id = create_player(client, "Alex", "Santos")
    csv_data = (
        "first_name,last_name,nickname,gender,skill_level,phone,birth_year,notes\n"
        "Alex,Santos,,male,novice,,, \n"
        "Casey,Lee,,unknown,novice,,, \n"
        "Riley,Park,,female,missing_level,,, \n"
        "Sam,Kim,,male,novice,,, \n"
    )
    response = client.post(
        "/api/players/import/preview",
        content=csv_data,
        headers={"Content-Type": "text/csv"},
    )
    assert response.status_code == 200
    rows = response.json()["rows"]
    assert rows[0]["duplicate_player_id"] == existing_id
    assert rows[0]["errors"]
    assert rows[1]["errors"]
    assert rows[2]["errors"]
    assert rows[3]["errors"] == []

    imported = client.post(
        "/api/players/import/commit",
        json={
            "rows": [
                {
                    "first_name": "Sam",
                    "last_name": "Kim",
                    "gender": "male",
                    "skill_level": "novice",
                }
            ]
        },
    )
    assert imported.status_code == 200
    assert imported.json()["created"] == 1

    duplicate_import = client.post(
        "/api/players/import/commit",
        json={
            "rows": [
                {
                    "first_name": "Sam",
                    "last_name": "Kim",
                    "gender": "male",
                    "skill_level": "novice",
                }
            ]
        },
    )
    assert duplicate_import.status_code == 409

    template = client.get("/api/players/import/template")
    assert template.status_code == 200
    assert template.text.startswith("first_name,last_name,nickname,gender,skill_level")


def test_anonymize_clears_player_data_and_rewrites_pair_label(
    organizer_client: TestClient,
    data_directory: Path,
) -> None:
    client = organizer_client
    player_a = create_player(client, "Alex", "Santos")
    player_b = create_player(client, "Jamie", "Reyes", "female")
    tournament = client.post(
        "/api/tournaments", json={"name": "Privacy Test"}
    ).json()
    division = client.post(
        f"/api/tournaments/{tournament['id']}/divisions",
        json={
            "name": "Mixed",
            "gender_group": "mixed",
            "skill_level": "novice",
            "format": "round_robin",
            "priority": 1,
        },
    ).json()
    entry = client.post(
        f"/api/divisions/{division['id']}/entries",
        json={"player_ids": [player_a, player_b]},
    ).json()

    response = client.delete(f"/api/players/{player_a}")
    assert response.status_code == 200
    assert response.json()["first_name"] == "Deleted"
    assert response.json()["last_name"] == "Player"
    assert response.json()["phone"] is None
    assert response.json()["birth_year"] is None
    assert response.json()["notes"] is None

    pair = client.get(f"/api/divisions/{division['id']}/entries").json()[0]
    assert pair["id"] == entry["id"]
    assert pair["display_name"] == "Player / Reyes"
    with sqlite3.connect(data_directory / "idink_tournament.db") as connection:
        audit_json = [
            row[0] or ""
            for row in connection.execute(
                "SELECT before_json FROM audit_log UNION ALL "
                "SELECT after_json FROM audit_log"
            )
        ]
    assert all("Santos" not in value and "555-0100" not in value for value in audit_json)


def test_skill_level_in_use_cannot_be_removed(organizer_client: TestClient) -> None:
    client = organizer_client
    create_player(client, "Alex", "Santos")
    current = client.get("/api/skill-levels").json()
    replacement = [level for level in current if level["key"] != "novice"]

    response = client.put("/api/skill-levels", json={"levels": replacement})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "skill_level_in_use"
