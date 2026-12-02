import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.api.audit import router as audit_router
from backend.app.api.draws import router as draws_router
from backend.app.api.players import router as players_router
from backend.app.api.settings import router as settings_router
from backend.app.api.skill_levels import router as skills_router
from backend.app.api.tournaments import router as tournaments_router
from backend.app.api.entries import router as entries_router
from backend.app.api.matches import organizer_router as matches_router
from backend.app.api.scheduling import organizer_router as scheduling_router
from backend.app.main import create_app
from backend.app.startup import initialize_database


PROTECTED_REQUESTS: list[tuple[str, str, dict[str, object]]] = [
    ("GET", "/api/system/settings", {}),
    ("PUT", "/api/system/settings", {"json": {"venue_name": "IDink"}}),
    ("POST", "/api/auth/logout", {}),
    ("GET", "/api/skill-levels", {}),
    ("PUT", "/api/skill-levels", {"json": {"levels": [{"key": "novice", "label": "Novice"}]}}),
    ("GET", "/api/players", {}),
    ("POST", "/api/players", {"json": {"first_name": "A", "last_name": "B", "gender": "male", "skill_level": "novice"}}),
    ("GET", "/api/players/import/template", {}),
    ("POST", "/api/players/import/preview", {"content": "first_name,last_name,gender,skill_level\nA,B,male,novice", "headers": {"Content-Type": "text/csv"}}),
    ("POST", "/api/players/import/commit", {"json": {"rows": [{"first_name": "A", "last_name": "B", "gender": "male", "skill_level": "novice"}]}}),
    ("GET", "/api/players/1", {}),
    ("PATCH", "/api/players/1", {"json": {"nickname": "A"}}),
    ("DELETE", "/api/players/1", {}),
    ("GET", "/api/tournaments", {}),
    ("POST", "/api/tournaments", {"json": {"name": "Event"}}),
    ("GET", "/api/tournaments/1", {}),
    ("PATCH", "/api/tournaments/1", {"json": {"name": "Event 2"}}),
    ("POST", "/api/tournaments/1/activate", {}),
    ("POST", "/api/tournaments/1/duplicate", {}),
    ("GET", "/api/tournaments/1/courts", {}),
    ("PUT", "/api/tournaments/1/courts", {"json": {"courts": [{"name": "Court 1"}]}}),
    ("PATCH", "/api/courts/1", {"json": {"is_available": False}}),
    ("GET", "/api/tournaments/1/divisions", {}),
    ("POST", "/api/tournaments/1/divisions", {"json": {"name": "Novice", "gender_group": "men", "skill_level": "novice", "format": "round_robin", "priority": 1}}),
    ("PATCH", "/api/divisions/1", {"json": {"name": "Updated"}}),
    ("DELETE", "/api/divisions/1", {}),
    ("GET", "/api/divisions/1/format-suggestion", {}),
    ("GET", "/api/divisions/1/round-rules", {}),
    ("PUT", "/api/divisions/1/round-rules", {"json": {"rules": []}}),
    ("GET", "/api/divisions/1/entries", {}),
    ("POST", "/api/divisions/1/entries", {"json": {"player_ids": [1, 2]}}),
    ("PATCH", "/api/entries/1", {"json": {"paid": True}}),
    ("POST", "/api/entries/1/replace-player", {"json": {"player_id": 3, "slot": 1}}),
    ("DELETE", "/api/entries/1", {}),
    ("POST", "/api/divisions/1/draw/start", {}),
    ("GET", "/api/divisions/1/draw", {}),
    ("POST", "/api/divisions/1/draw/reveal-next", {}),
    ("POST", "/api/divisions/1/draw/reveal-all", {}),
    ("POST", "/api/divisions/1/draw/restart", {"json": {"confirm": True}}),
    ("PUT", "/api/divisions/1/draw/adjust", {"json": {"pools": [[1, 2], [3, 4]]}}),
    ("POST", "/api/divisions/1/lock", {}),
    ("POST", "/api/matches/1/score", {"json": {"games": [{"a": 11, "b": 0}]}}),
    ("POST", "/api/matches/1/edit-score/preview", {"json": {"games": [{"a": 11, "b": 0}]}}),
    ("PUT", "/api/matches/1/score", {"json": {"games": [{"a": 11, "b": 0}], "confirm_recompute": True}}),
    ("POST", "/api/matches/1/forfeit", {"json": {"forfeit_by_entry_id": 1}}),
    ("POST", "/api/matches/1/retire", {"json": {"retiring_entry_id": 1, "games": []}}),
    ("POST", "/api/tournaments/1/queue/assign", {"json": {}}),
    ("PUT", "/api/matches/1/court", {"json": {"court_id": 1}}),
    ("POST", "/api/matches/1/start", {"json": {"court_id": 1}}),
    ("POST", "/api/entries/1/withdraw", {}),
    ("POST", "/api/divisions/1/knockout/generate", {}),
    ("POST", "/api/divisions/1/unlock", {"json": {"confirm": True}}),
    ("GET", "/api/tournaments/1/audit", {}),
]


@pytest.mark.parametrize(
    ("method", "path", "request_options"),
    PROTECTED_REQUESTS,
    ids=[f"{method}-{path}" for method, path, _options in PROTECTED_REQUESTS],
)
def test_every_organizer_route_rejects_missing_token(
    api_client: TestClient,
    method: str,
    path: str,
    request_options: dict[str, object],
) -> None:
    response = api_client.request(method, path, **request_options)

    assert response.status_code == 401
    assert response.json()["error"]["message"]


def test_setup_login_logout_and_pin_recovery(
    api_client: TestClient,
    data_directory: Path,
) -> None:
    assert api_client.get("/api/auth/status").json() == {"setup_complete": False}
    setup = api_client.post("/api/auth/setup", json={"pin": "1234"})
    recovery_code = setup.json()["recovery_code"]
    database_path = data_directory / "idink_tournament.db"
    with sqlite3.connect(database_path) as connection:
        pin_hash = connection.execute(
            "SELECT value FROM app_meta WHERE key='pin_hash'"
        ).fetchone()[0]
        recovery_hash = connection.execute(
            "SELECT value FROM app_meta WHERE key='recovery_code_hash'"
        ).fetchone()[0]
        audit_rows = connection.execute(
            "SELECT action, before_json, after_json FROM audit_log"
        ).fetchall()
    assert pin_hash != "1234"
    assert recovery_hash != recovery_code
    assert any(row[0] == "pin_setup" for row in audit_rows)

    login = api_client.post("/api/auth/login", json={"pin": "1234"})
    token = login.json()["session_token"]
    api_client.headers.update({"Authorization": f"Bearer {token}"})
    assert api_client.get("/api/system/settings").status_code == 200
    with sqlite3.connect(database_path) as connection:
        login_audit = connection.execute(
            "SELECT before_json, after_json FROM audit_log "
            "WHERE action='organizer_login'"
        ).fetchone()
    assert login_audit is not None
    assert token not in (login_audit[0] or "") + (login_audit[1] or "")

    assert api_client.post("/api/auth/logout").status_code == 204
    api_client.headers.pop("Authorization")
    assert api_client.get("/api/system/settings").status_code == 401

    recovered = api_client.post(
        "/api/auth/recover",
        json={"recovery_code": recovery_code, "pin": "5678"},
    )
    assert recovered.status_code == 204
    assert api_client.post("/api/auth/login", json={"pin": "1234"}).status_code == 401
    assert api_client.post("/api/auth/login", json={"pin": "5678"}).status_code == 200
    reused_code = api_client.post(
        "/api/auth/recover",
        json={"recovery_code": recovery_code, "pin": "9999"},
    )
    assert reused_code.status_code == 401


def test_invalid_pin_is_rejected_and_setup_is_one_time(api_client: TestClient) -> None:
    assert api_client.post("/api/auth/setup", json={"pin": "12"}).status_code == 422
    assert api_client.post("/api/auth/setup", json={"pin": "1234"}).status_code == 200
    duplicate_setup = api_client.post("/api/auth/setup", json={"pin": "4321"})
    assert duplicate_setup.status_code == 409


def test_router_protection_is_applied_at_router_level() -> None:
    protected_routers = (
        settings_router,
        skills_router,
        players_router,
        tournaments_router,
        entries_router,
        draws_router,
        matches_router,
        scheduling_router,
        audit_router,
    )
    for router in protected_routers:
        assert router.dependencies
        assert any(
            dependency.dependency.__name__ == "require_organizer"
            for dependency in router.dependencies
        )


def test_new_app_lifespan_uses_migrated_database(data_directory: Path) -> None:
    initialize_database(data_directory)
    with TestClient(create_app(initialize=False, data_directory=data_directory)) as client:
        response = client.get("/api/auth/status")
    assert response.status_code == 200
