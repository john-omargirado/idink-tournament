import socket

from backend.app.launcher import find_available_port


def test_port_selection_falls_back_when_default_is_in_use() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as occupied_socket:
        occupied_socket.bind(("127.0.0.1", 0))
        occupied_socket.listen()
        occupied_port = int(occupied_socket.getsockname()[1])

        fallback_port = find_available_port("127.0.0.1", occupied_port)

        assert fallback_port != occupied_port


def test_port_selection_uses_default_when_available() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        available_port = int(probe.getsockname()[1])

    assert find_available_port("127.0.0.1", available_port) == available_port
