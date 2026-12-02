from datetime import datetime, timedelta, timezone

import pytest

from backend.app.engine.scheduler import (
    QueueItem,
    ScheduleCourt,
    ScheduleMatch,
    build_queue,
    estimate_finish_time,
    next_assignable,
)


NOW = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)


def _ready(
    match_id: int,
    *,
    priority: int = 1,
    minutes_waiting: int = 1,
    players: tuple[int, ...] = (1, 2, 3, 4),
    court_id: int | None = None,
) -> ScheduleMatch:
    return ScheduleMatch(
        id=match_id,
        division_priority=priority,
        ready_at=NOW - timedelta(minutes=minutes_waiting),
        player_ids=players,
        status="ready",
        court_id=court_id,
    )


def test_queue_orders_by_priority_then_longest_wait_then_match_id() -> None:
    matches = (
        _ready(3, priority=1, minutes_waiting=5),
        _ready(2, priority=1, minutes_waiting=5),
        _ready(1, priority=2, minutes_waiting=20),
        _ready(4, priority=1, minutes_waiting=2),
    )

    queue = build_queue(
        matches,
        (ScheduleCourt(10, 1, True),),
        now=NOW,
        rest_minutes=10,
        match_minutes=20,
        changeover_minutes=3,
    )

    assert [item.match.id for item in queue] == [2, 3, 4, 1]


def test_next_assignable_skips_higher_priority_pair_in_rest_window() -> None:
    waiting = _ready(1, priority=1, players=(10, 11, 12, 13))
    ready = _ready(2, priority=2, players=(20, 21, 22, 23))
    previous = ScheduleMatch(
        id=3,
        division_priority=1,
        ready_at=NOW - timedelta(minutes=20),
        player_ids=(10, 11, 30, 31),
        status="completed",
        court_id=10,
        started_at=NOW - timedelta(minutes=15),
        completed_at=NOW - timedelta(minutes=5),
    )

    queue = build_queue(
        (waiting, ready, previous),
        (ScheduleCourt(10, 1, True), ScheduleCourt(11, 2, True)),
        now=NOW,
        rest_minutes=10,
        match_minutes=20,
        changeover_minutes=3,
    )

    assert queue[0].waiting_reason == "player_resting"
    assert queue[0].blocked_player_id == 10
    assert queue[0].available_at == NOW + timedelta(minutes=5)
    assert next_assignable(queue) is not None
    assert next_assignable(queue).match.id == 2


def test_player_can_play_at_the_exact_end_of_the_rest_window() -> None:
    candidate = _ready(1, players=(10, 11, 12, 13))
    previous = ScheduleMatch(
        id=2,
        division_priority=1,
        ready_at=NOW - timedelta(minutes=20),
        player_ids=(10, 11, 30, 31),
        status="completed",
        court_id=10,
        started_at=NOW - timedelta(minutes=30),
        completed_at=NOW - timedelta(minutes=10),
    )

    queue = build_queue(
        (candidate, previous),
        (ScheduleCourt(10, 1, True), ScheduleCourt(11, 2, True)),
        now=NOW,
        rest_minutes=10,
        match_minutes=20,
        changeover_minutes=3,
    )

    assert queue[0].match.id == candidate.id
    assert queue[0].can_assign
    assert queue[0].waiting_reason is None


def test_player_in_progress_blocks_another_division_and_reports_estimate() -> None:
    candidate = _ready(1, players=(40, 41, 42, 43))
    playing = ScheduleMatch(
        id=2,
        division_priority=2,
        ready_at=NOW - timedelta(minutes=20),
        player_ids=(40, 41, 50, 51),
        status="in_progress",
        court_id=10,
        started_at=NOW - timedelta(minutes=30),
    )

    queue = build_queue(
        (candidate, playing),
        (ScheduleCourt(10, 1, True), ScheduleCourt(11, 2, True)),
        now=NOW,
        rest_minutes=10,
        match_minutes=20,
        changeover_minutes=3,
    )

    assert queue[0].waiting_reason == "player_busy"
    assert queue[0].blocked_player_id == 40
    assert queue[0].available_at == NOW + timedelta(minutes=10)


def test_assigned_ready_match_reserves_its_court_and_players() -> None:
    assigned = _ready(1, players=(1, 2, 3, 4), court_id=10)
    candidate = _ready(2, players=(1, 5, 6, 7))

    queue = build_queue(
        (assigned, candidate),
        (ScheduleCourt(10, 1, True),),
        now=NOW,
        rest_minutes=10,
        match_minutes=20,
        changeover_minutes=3,
    )

    assert queue[0].waiting_reason == "assigned"
    assert queue[1].waiting_reason == "player_busy"
    assert queue[1].blocked_player_id == 1
    assert queue[1].available_at == NOW + timedelta(minutes=30)
    assert queue[1].available_court_ids == ()


def test_in_progress_match_remains_busy_even_after_estimated_duration() -> None:
    candidate = _ready(1)
    playing = ScheduleMatch(
        id=2,
        division_priority=1,
        ready_at=NOW - timedelta(minutes=60),
        player_ids=(5, 6, 7, 8),
        status="in_progress",
        court_id=10,
        started_at=NOW - timedelta(minutes=60),
    )

    queue = build_queue(
        (candidate, playing),
        (ScheduleCourt(10, 1, True),),
        now=NOW,
        rest_minutes=10,
        match_minutes=20,
        changeover_minutes=3,
    )

    assert queue[0].waiting_reason == "court_busy"
    assert queue[0].available_at is None


def test_court_changeover_blocks_assignment_until_elapsed() -> None:
    candidate = _ready(1)
    previous = ScheduleMatch(
        id=2,
        division_priority=1,
        ready_at=NOW - timedelta(minutes=30),
        player_ids=(10, 11, 12, 13),
        status="completed",
        court_id=10,
        started_at=NOW - timedelta(minutes=20),
        completed_at=NOW - timedelta(minutes=1),
    )

    queue = build_queue(
        (candidate, previous),
        (ScheduleCourt(10, 1, True),),
        now=NOW,
        rest_minutes=10,
        match_minutes=20,
        changeover_minutes=3,
    )

    assert queue[0].waiting_reason == "court_busy"
    assert queue[0].available_at == NOW + timedelta(minutes=2)


def test_unavailable_court_with_active_match_is_not_assigned_or_cleared() -> None:
    candidate = _ready(1)
    playing = ScheduleMatch(
        id=2,
        division_priority=1,
        ready_at=NOW,
        player_ids=(10, 11, 12, 13),
        status="in_progress",
        court_id=10,
        started_at=NOW,
    )
    court = ScheduleCourt(10, 1, False)

    queue = build_queue(
        (candidate, playing),
        (court,),
        now=NOW,
        rest_minutes=10,
        match_minutes=20,
        changeover_minutes=3,
    )

    assert queue[0].waiting_reason == "court_busy"
    assert playing.status == "in_progress"
    assert playing.court_id == 10
    assert not court.is_available


def test_finish_estimate_uses_parallel_waves_and_changeover() -> None:
    assert estimate_finish_time(
        remaining_matches=7,
        available_courts=3,
        match_minutes=20,
        changeover_minutes=3,
        now=NOW,
    ) == NOW + timedelta(minutes=66)


def test_finish_estimate_is_now_when_no_matches_remain() -> None:
    assert estimate_finish_time(
        remaining_matches=0,
        available_courts=3,
        match_minutes=20,
        changeover_minutes=3,
        now=NOW,
    ) == NOW


def test_finish_estimate_is_unavailable_without_an_available_court() -> None:
    assert estimate_finish_time(
        remaining_matches=2,
        available_courts=0,
        match_minutes=20,
        changeover_minutes=3,
        now=NOW,
    ) is None


@pytest.mark.parametrize(
    ("remaining_matches", "available_courts", "match_minutes", "changeover_minutes"),
    [
        (-1, 1, 20, 3),
        (1, -1, 20, 3),
        (1, 1, 0, 3),
        (1, 1, 20, -1),
    ],
)
def test_invalid_finish_estimate_inputs_raise(
    remaining_matches: int,
    available_courts: int,
    match_minutes: int,
    changeover_minutes: int,
) -> None:
    with pytest.raises(ValueError):
        estimate_finish_time(
            remaining_matches=remaining_matches,
            available_courts=available_courts,
            match_minutes=match_minutes,
            changeover_minutes=changeover_minutes,
            now=NOW,
        )


def test_next_assignable_returns_none_when_no_queue_item_can_play() -> None:
    queue = (
        QueueItem(
            _ready(1),
            waiting_reason="court_busy",
            blocked_player_id=None,
            available_at=None,
            can_assign=False,
        ),
    )
    assert next_assignable(queue) is None
