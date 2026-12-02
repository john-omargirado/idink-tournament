import os
import sys
from pathlib import Path

from backend.app import __version__

APP_NAME = "IDinkTournament"
DEFAULT_PORT = 8765
SERVER_HOST = "0.0.0.0"
CURRENT_SCHEMA_VERSION = 3
APP_VERSION = __version__


class StartupError(RuntimeError):
    pass


def get_data_directory() -> Path:
    appdata = os.environ.get("APPDATA")
    if not appdata:
        raise StartupError("The Windows APPDATA folder could not be found.")
    return Path(appdata) / APP_NAME


def get_resource_directory() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "backend" / "app"
    return Path(__file__).resolve().parent


def get_changelog_path() -> Path:
    if getattr(sys, "frozen", False):
        return get_resource_directory() / "CHANGELOG.md"
    return Path(__file__).resolve().parents[2] / "docs" / "CHANGELOG.md"
