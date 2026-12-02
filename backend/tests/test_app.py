import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.startup import initialize_database


def test_health_and_about_routes(data_directory: Path) -> None:
    initialize_database(data_directory)
    app = create_app(initialize=False, data_directory=data_directory)

    with TestClient(app) as client:
        health = client.get("/api/system/health")
        about = client.get("/api/system/about")

    assert health.json() == {"status": "ok"}
    assert about.status_code == 200
    assert about.json()["version"] == "0.1.0"
    assert about.json()["schema_version"] == 4
    assert "Initial installable skeleton" in about.json()["changelog"]


def test_about_route_fails_clearly_if_schema_version_is_missing(
    data_directory: Path,
) -> None:
    database_path = initialize_database(data_directory)
    with sqlite3.connect(database_path) as connection:
        connection.execute("DELETE FROM app_meta WHERE key='schema_version'")
    app = create_app(initialize=False, data_directory=data_directory)

    with TestClient(app) as client:
        response = client.get("/api/system/about")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "service_unavailable"
    assert "schema version is missing" in response.json()["error"]["message"]
