from typing import Protocol


class EventPublisher(Protocol):
    def publish(self, event: str, payload: dict[str, object]) -> None: ...


class NoOpEventPublisher:
    def publish(self, event: str, payload: dict[str, object]) -> None:
        return None
