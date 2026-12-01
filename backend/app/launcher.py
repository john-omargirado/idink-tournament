import os
import socket
import sys
import webbrowser
from pathlib import Path

import uvicorn

from backend.app.config import DEFAULT_PORT, SERVER_HOST, StartupError, get_data_directory
from backend.app.main import create_app
from backend.app.startup import initialize_database


def find_available_port(host: str = SERVER_HOST, default_port: int = DEFAULT_PORT) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server_socket:
        try:
            server_socket.bind((host, default_port))
            return default_port
        except OSError:
            server_socket.bind((host, 0))
            return int(server_socket.getsockname()[1])


def main() -> None:
    _redirect_missing_console_streams()
    try:
        data_directory = get_data_directory()
        initialize_database(data_directory)
        port = find_available_port()
    except (StartupError, OSError) as error:
        show_startup_error(str(error))
        return

    url = f"http://127.0.0.1:{port}/"
    application = create_app(
        initialize=False,
        data_directory=data_directory,
        browser_url=url,
    )
    try:
        uvicorn.run(application, host=SERVER_HOST, port=port, log_level="warning")
    except Exception as error:
        show_startup_error(f"The app could not continue running: {error}")


def _redirect_missing_console_streams() -> None:
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")


def show_startup_error(message: str) -> None:
    print(message, file=sys.stderr)
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(
                None,
                message,
                "IDink Tournament Manager",
                0x10,
            )
        except OSError:
            pass


if __name__ == "__main__":
    main()
