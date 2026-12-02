from dataclasses import dataclass
from datetime import datetime, timedelta
from math import ceil
from typing import Literal


WaitingReason = Literal[
    "assigned",
    "court_busy",
    "player_busy",
    "player_resting",
]


@dataclass(frozen=True, slots=True)
class ScheduleCourt:
    id: int
    sort_order: int
    is_available: bool


@dataclass(frozen=True, slots=True)
class ScheduleMatch:
    id: int
    division_priority: int
    ready_at: datetime
    player_ids: tuple[int, ...]
    status: str
    court_id: int | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    is_bye: bool = False


@dataclass(frozen=True, slots=True)
class QueueItem:
    match: ScheduleMatch
    waiting_reason: WaitingReason | None
    blocked_player_id: int | None
    available_at: datetime | None
    can_assign: bool
    available_court_ids: tuple[int, ...] = ()


def build_queue(
    matches: tuple[ScheduleMatch, ...],
    courts: tuple[ScheduleCourt, ...],
    *,
    now: datetime,
    rest_minutes: int,
    match_minutes: int,
    changeover_minutes: int,
) -> tuple[QueueItem, ...]:
    if rest_minutes < 0 or match_minutes < 1 or changeover_minutes < 0:
        raise ValueError("Schedule durations are invalid.")

    court_busy_until, court_reserved = _court_availability(
        matches,
        now=now,
        match_minutes=match_minutes,
        changeover_minutes=changeover_minutes,
    )
    player_busy_until, player_reserved = _player_availability(
        matches,
        now=now,
        rest_minutes=rest_minutes,
        match_minutes=match_minutes,
    )
    available_courts = [
        court
        for court in courts
        if court.is_available
        and court.id not in court_reserved
        and court_busy_until.get(court.id, now) <= now
    ]
    available_court_ids = tuple(
        court.id
        for court in sorted(available_courts, key=lambda court: court.sort_order)
    )
    next_court_available = min(
        (
            court_busy_until[court.id]
            for court in courts
            if court.is_available
            and court.id not in court_reserved
            and court.id in court_busy_until
            and court_busy_until[court.id] > now
        ),
        default=None,
    )

    ready = sorted(
        (
            match
            for match in matches
            if match.status == "ready" and not match.is_bye
        ),
        key=lambda match: (match.division_priority, match.ready_at, match.id),
    )
    queue: list[QueueItem] = []
    for match in ready:
        if match.court_id is not None:
            queue.append(
                QueueItem(
                    match,
                    "assigned",
                    None,
                    None,
                    can_assign=False,
                    available_court_ids=available_court_ids,
                )
            )
            continue

        blockers: list[tuple[int, datetime | None, WaitingReason]] = []
        for player_id in match.player_ids:
            if player_id in player_reserved:
                blockers.append(
                    (player_id, player_busy_until.get(player_id), "player_busy")
                )
                continue
            available_at = player_busy_until.get(player_id)
            if available_at is not None and available_at > now:
                blockers.append((player_id, available_at, "player_resting"))
        if blockers:
            blocked_player, available_at, reason = max(
                blockers,
                key=lambda blocker: (
                    blocker[1] is None,
                    blocker[1] or now,
                    -blocker[0],
                ),
            )
            queue.append(
                QueueItem(
                    match,
                    reason,
                    blocked_player,
                    available_at,
                    can_assign=False,
                    available_court_ids=available_court_ids,
                )
            )
        elif not available_courts:
            queue.append(
                QueueItem(
                    match,
                    "court_busy",
                    None,
                    next_court_available,
                    can_assign=False,
                    available_court_ids=available_court_ids,
                )
            )
        else:
            queue.append(
                QueueItem(
                    match,
                    None,
                    None,
                    None,
                    can_assign=True,
                    available_court_ids=available_court_ids,
                )
            )
    return tuple(queue)


def next_assignable(queue: tuple[QueueItem, ...]) -> QueueItem | None:
    return next((item for item in queue if item.can_assign), None)


def estimate_finish_time(
    *,
    remaining_matches: int,
    available_courts: int,
    match_minutes: int,
    changeover_minutes: int,
    now: datetime,
) -> datetime | None:
    if remaining_matches < 0 or available_courts < 0:
        raise ValueError("Counts cannot be negative.")
    if match_minutes < 1 or changeover_minutes < 0:
        raise ValueError("Schedule durations are invalid.")
    if remaining_matches == 0:
        return now
    if available_courts == 0:
        return None

    waves = ceil(remaining_matches / available_courts)
    duration_minutes = waves * match_minutes + max(0, waves - 1) * changeover_minutes
    return now + timedelta(minutes=duration_minutes)


def _court_availability(
    matches: tuple[ScheduleMatch, ...],
    *,
    now: datetime,
    match_minutes: int,
    changeover_minutes: int,
) -> tuple[dict[int, datetime], set[int]]:
    busy_until: dict[int, datetime] = {}
    reserved: set[int] = set()
    for match in matches:
        if match.court_id is None:
            continue
        if match.status == "ready":
            reserved.add(match.court_id)
        elif match.status == "in_progress":
            started_at = match.started_at or now
            reserved.add(match.court_id)
            busy_until[match.court_id] = (
                max(now, started_at + timedelta(minutes=match_minutes))
                + timedelta(minutes=changeover_minutes)
            )
        elif match.status in {"completed", "forfeited"} and match.started_at:
            completed_at = match.completed_at or now
            busy_until[match.court_id] = completed_at + timedelta(
                minutes=changeover_minutes
            )
    return busy_until, reserved


def _player_availability(
    matches: tuple[ScheduleMatch, ...],
    *,
    now: datetime,
    rest_minutes: int,
    match_minutes: int,
) -> tuple[dict[int, datetime | None], set[int]]:
    available_at: dict[int, datetime | None] = {}
    reserved: set[int] = set()
    for match in matches:
        if match.status == "ready" and match.court_id is not None:
            reserved.update(match.player_ids)
            estimated_completion = now + timedelta(
                minutes=match_minutes + rest_minutes
            )
            for player_id in match.player_ids:
                _keep_latest(available_at, player_id, estimated_completion)
        elif match.status == "in_progress":
            started_at = match.started_at or now
            reserved.update(match.player_ids)
            player_available = max(
                now,
                started_at + timedelta(minutes=match_minutes),
            ) + timedelta(
                minutes=rest_minutes
            )
            for player_id in match.player_ids:
                _keep_latest(available_at, player_id, player_available)
        elif match.status in {"completed", "forfeited"} and match.started_at:
            completed_at = match.completed_at or now
            player_available = completed_at + timedelta(minutes=rest_minutes)
            for player_id in match.player_ids:
                _keep_latest(available_at, player_id, player_available)
    return available_at, reserved


def _keep_latest(
    available_at: dict[int, datetime | None],
    player_id: int,
    candidate: datetime,
) -> None:
    current = available_at.get(player_id)
    if player_id not in available_at or current is None or candidate > current:
        available_at[player_id] = candidate
