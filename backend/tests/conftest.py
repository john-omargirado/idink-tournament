from pathlib import Path

import pytest


@pytest.fixture
def data_directory(tmp_path: Path) -> Path:
    return tmp_path / "IDinkTournament"
