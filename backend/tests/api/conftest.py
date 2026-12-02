from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.startup import initialize_database


@pytest.fixture
def api_client(data_directory: Path) -> TestClient:
    initialize_database(data_directory)
    with TestClient(create_app(initialize=False, data_directory=data_directory)) as client:
        yield client


@pytest.fixture
def organizer_client(api_client: TestClient) -> TestClient:
    response = api_client.post("/api/auth/setup", json={"pin": "1234"})
    assert response.status_code == 200
    response = api_client.post("/api/auth/login", json={"pin": "1234"})
    assert response.status_code == 200
    api_client.headers.update(
        {"Authorization": f"Bearer {response.json()['session_token']}"}
    )
    return api_client


@pytest.fixture
def tournament_builder(organizer_client: TestClient):
    def build(
        name: str,
        divisions: list[tuple[str, str, int]],
    ) -> tuple[int, dict[str, tuple[int, list[int]]]]:
        tournament = organizer_client.post(
            "/api/tournaments",
            json={"name": name},
        ).json()
        result: dict[str, tuple[int, list[int]]] = {}
        next_player = 1
        for division_name, division_format, pair_count in divisions:
            division = organizer_client.post(
                f"/api/tournaments/{tournament['id']}/divisions",
                json={
                    "name": division_name,
                    "gender_group": "men",
                    "skill_level": "novice",
                    "format": division_format,
                    "priority": len(result) + 1,
                },
            ).json()
            entry_ids: list[int] = []
            for pair_index in range(pair_count):
                player_ids: list[int] = []
                for member_index in range(2):
                    response = organizer_client.post(
                        "/api/players",
                        json={
                            "first_name": f"Player{next_player}",
                            "last_name": f"Member{next_player}",
                            "gender": "male",
                            "skill_level": "novice",
                        },
                    )
                    assert response.status_code == 201, response.text
                    player_ids.append(response.json()["id"])
                    next_player += 1
                entry = organizer_client.post(
                    f"/api/divisions/{division['id']}/entries",
                    json={"player_ids": player_ids},
                )
                assert entry.status_code == 201, entry.text
                entry_ids.append(entry.json()["id"])
            result[division_name] = (division["id"], entry_ids)
        return tournament["id"], result

    return build
