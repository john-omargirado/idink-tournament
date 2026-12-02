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
