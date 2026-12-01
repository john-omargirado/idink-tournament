from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy.engine import URL

from backend.app.config import get_resource_directory
from backend.app.database import create_database_engine


def upgrade_database(database_path: Path, revision: str = "head") -> None:
    config = Config(str(get_resource_directory() / "migrations" / "alembic.ini"))
    database_url = URL.create("sqlite", database=str(database_path))
    config.set_main_option(
        "sqlalchemy.url",
        database_url.render_as_string(hide_password=False).replace("%", "%%"),
    )
    engine = create_database_engine(database_path)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            connection.exec_driver_sql("PRAGMA journal_mode=WAL")
            config.attributes["connection"] = connection
            command.upgrade(config, revision)
    finally:
        engine.dispose()
