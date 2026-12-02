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


def test_serves_built_frontend_assets_from_assets_directory(
    tmp_path: Path,
    monkeypatch,
) -> None:
    static_directory = tmp_path / "backend" / "app" / "static"
    assets_directory = static_directory / "assets"
    assets_directory.mkdir(parents=True)
    (static_directory / "index.html").write_text(
        '<script type="module" src="/assets/app.js"></script>',
        encoding="utf-8",
    )
    (assets_directory / "app.js").write_text("document.body.dataset.ready = 'true';")
    (assets_directory / "app.css").write_text("body { color: black; }")
    monkeypatch.setattr(
        "backend.app.main.get_resource_directory",
        lambda: tmp_path / "backend" / "app",
    )
    app = create_app(initialize=False, data_directory=tmp_path / "data")

    with TestClient(app) as client:
        index = client.get("/")
        javascript = client.get("/assets/app.js")
        stylesheet = client.get("/assets/app.css")

    assert index.status_code == 200
    assert 'src="/assets/app.js"' in index.text
    assert javascript.status_code == 200
    assert "javascript" in javascript.headers["content-type"]
    assert "document.body.dataset.ready" in javascript.text
    assert stylesheet.status_code == 200
    assert stylesheet.headers["content-type"].startswith("text/css")
