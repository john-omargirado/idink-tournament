from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from typing import NoReturn

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.errors import ApiError
from backend.app.engine.scheduler import (
    QueueItem,
    ScheduleCourt,
    ScheduleMatch,
    build_queue,
    estimate_finish_time,
    next_assignable,
)
from backend.app.models.court import Court
from backend.app.models.division import Division
from backend.app.models.entry_player import EntryPlayer
from backend.app.models.match import Match
from backend.app.models.player import Player
from backend.app.models.tournament import Tournament
from backend.app.schemas.matches import MatchResponse
from backend.app.schemas.scheduling import (
    CourtStatusResponse,
    CourtState,
    QueueItemResponse,
    ScheduleEstimateResponse,
    ScheduleQueueResponse,
)
from backend.app.services import match_service
from backend.app.services.audit_service import record_audit
from backend.app.services.tournament_service import get_tournament


@dataclass(frozen=True, slots=True)
class _ScheduleContext:
    tournament: Tournament
    courts: tuple[Court, ...]
    matches: tuple[Match, ...]
    schedule_matches: tuple[ScheduleMatch, ...]
    divisions: dict[int, Division]
    player_names: dict[int, str]
    now: datetime

    @property
    def schedule_courts(self) -> tuple[ScheduleCourt, ...]:
        return tuple(
            ScheduleCourt(court.id, court.sort_order, court.is_available)
            for court in self.courts
        )

    @property
    def queue(self) -> tuple[QueueItem, ...]:
        return build_queue(
            self.schedule_matches,
            self.schedule_courts,
            now=self.now,
            rest_minutes=self.tournament.rest_minutes,
            match_minutes=self.tournament.match_minutes,
            changeover_minutes=self.tournament.changeover_minutes,
        )


def get_queue(
    session: Session,
    tournament_id: int,
    *,
    now: datetime | None = None,
) -> ScheduleQueueResponse:
    context = _load_context(session, tournament_id, now=now)
    queue = context.queue
    matches_by_id = {match.id: match for match in context.matches}
    responses = match_service._match_responses(
        session,
        [matches_by_id[item.match.id] for item in queue],
    )
    response_by_id = {response.id: response for response in responses}
    return ScheduleQueueResponse(
        tournament_id=tournament_id,
        items=[
            QueueItemResponse(
                match=response_by_id[item.match.id],
                division_name=context.divisions[
                    matches_by_id[item.match.id].division_id
                ].name,
                division_priority=item.match.division_priority,
                waiting_reason=item.waiting_reason,
                blocked_player_name=(
                    context.player_names.get(item.blocked_player_id)
                    if item.blocked_player_id is not None
                    else None
                ),
                available_at=item.available_at,
                can_assign=item.can_assign,
            )
            for item in queue
        ],
    )


def get_court_status(
    session: Session,
    tournament_id: int,
    *,
    now: datetime | None = None,
) -> list[CourtStatusResponse]:
    context = _load_context(session, tournament_id, now=now)
    matches_by_court: dict[int, list[Match]] = defaultdict(list)
    for match in context.matches:
        if match.court_id is not None:
            matches_by_court[match.court_id].append(match)

    current_by_court: dict[int, Match | None] = {}
    states: dict[int, tuple[CourtState, datetime | None]] = {}
    for court in context.courts:
        rows = matches_by_court[court.id]
        in_progress = next(
            (match for match in rows if match.status == "in_progress"),
            None,
        )
        assigned = next(
            (match for match in rows if match.status == "ready"),
            None,
        )
        changeover_match = _latest_changeover(rows, context)
        if not court.is_available:
            state = ("unavailable", None)
            current_by_court[court.id] = in_progress or assigned
        elif in_progress is not None:
            state = (
                "in_progress",
                _estimated_court_available_at(in_progress, context),
            )
            current_by_court[court.id] = in_progress
        elif assigned is not None:
            state = ("assigned", None)
            current_by_court[court.id] = assigned
        elif changeover_match is not None:
            state = (
                "changeover",
                _parse_datetime(changeover_match.completed_at)
                + timedelta(minutes=context.tournament.changeover_minutes),
            )
            current_by_court[court.id] = changeover_match
        else:
            state = ("available", None)
            current_by_court[court.id] = None
        states[court.id] = state

    match_rows = [
        match for match in current_by_court.values() if match is not None
    ]
    response_by_id = {
        response.id: response
        for response in match_service._match_responses(session, match_rows)
    }
    responses: list[CourtStatusResponse] = []
    for court in context.courts:
        current_match = current_by_court[court.id]
        responses.append(
            CourtStatusResponse(
                id=court.id,
                tournament_id=court.tournament_id,
                name=court.name,
                sort_order=court.sort_order,
                is_available=court.is_available,
                state=states[court.id][0],
                available_at=states[court.id][1],
                match=response_by_id[current_match.id] if current_match else None,
            )
        )
    return responses


def get_schedule_estimate(
    session: Session,
    tournament_id: int,
    *,
    now: datetime | None = None,
) -> ScheduleEstimateResponse:
    context = _load_context(session, tournament_id, now=now)
    remaining = sum(
        not match.is_bye and match.status not in {"completed", "forfeited"}
        for match in context.matches
    )
    available_courts = sum(court.is_available for court in context.courts)
    finish = estimate_finish_time(
        remaining_matches=remaining,
        available_courts=available_courts,
        match_minutes=context.tournament.match_minutes,
        changeover_minutes=context.tournament.changeover_minutes,
        now=context.now,
    )
    closing_time = _parse_closing_time(context.tournament.closing_time)
    exceeds_closing_time = False
    if finish is not None and closing_time is not None:
        local_now = context.now.astimezone()
        closing_at = datetime.combine(
            local_now.date(),
            closing_time,
            tzinfo=local_now.tzinfo,
        )
        exceeds_closing_time = finish.astimezone() > closing_at
    return ScheduleEstimateResponse(
        tournament_id=tournament_id,
        remaining_matches=remaining,
        available_courts=available_courts,
        estimated_finish_at=finish,
        closing_time=context.tournament.closing_time,
        exceeds_closing_time=exceeds_closing_time,
    )


def assign_next(
    session: Session,
    tournament_id: int,
    *,
    court_id: int | None,
    now: datetime | None = None,
) -> MatchResponse:
    context = _load_context(session, tournament_id, now=now)
    queue = context.queue
    selected = next_assignable(queue)
    if selected is None:
        _raise_queue_conflict(queue, context)
    if court_id is None:
        available_ids = selected.available_court_ids
        if not available_ids:
            raise ApiError(409, "court_busy", "No court is currently available.")
        court_id = available_ids[0]
    _require_available_court(court_id, selected, context)
    match = next(row for row in context.matches if row.id == selected.match.id)
    before = _assignment_snapshot(match)
    match.court_id = court_id
    match.updated_at = _timestamp(context.now)
    record_audit(
        session,
        action="match_assigned",
        entity_type="match",
        entity_id=match.id,
        before=before,
        after=_assignment_snapshot(match),
        tournament_id=tournament_id,
    )
    session.commit()
    return match_service.get_match(session, match.id)


def assign_match(
    session: Session,
    match_id: int,
    court_id: int,
    *,
    now: datetime | None = None,
) -> MatchResponse:
    row, context, item = _candidate_item(session, match_id, now=now)
    _require_assignable(item, context)
    _require_available_court(court_id, item, context)
    before = _assignment_snapshot(row)
    row.court_id = court_id
    row.updated_at = _timestamp(context.now)
    record_audit(
        session,
        action="match_court_changed",
        entity_type="match",
        entity_id=row.id,
        before=before,
        after=_assignment_snapshot(row),
        tournament_id=context.tournament.id,
    )
    session.commit()
    return match_service.get_match(session, row.id)


def start_match(
    session: Session,
    match_id: int,
    court_id: int,
    *,
    now: datetime | None = None,
) -> MatchResponse:
    row, context, item = _candidate_item(session, match_id, now=now)
    if row.is_bye or row.entry_a_id is None or row.entry_b_id is None:
        raise ApiError(409, "match_not_ready", "Both pairs must be known to start.")
    _require_assignable(item, context)
    _require_available_court(court_id, item, context)
    before = _assignment_snapshot(row)
    row.court_id = court_id
    row.status = "in_progress"
    row.started_at = _timestamp(context.now)
    row.updated_at = row.started_at
    context.tournament.status = "in_progress"
    context.tournament.updated_at = row.started_at
    record_audit(
        session,
        action="match_started",
        entity_type="match",
        entity_id=row.id,
        before=before,
        after={
            **_assignment_snapshot(row),
            "started_at": row.started_at,
        },
        tournament_id=context.tournament.id,
    )
    session.commit()
    return match_service.get_match(session, row.id)


def _candidate_item(
    session: Session,
    match_id: int,
    *,
    now: datetime | None,
) -> tuple[Match, _ScheduleContext, QueueItem]:
    row = session.get(Match, match_id)
    if row is None:
        raise ApiError(404, "match_not_found", "Match was not found.")
    division = session.get(Division, row.division_id)
    if division is None:
        raise ApiError(404, "division_not_found", "Division was not found.")
    context = _load_context(session, division.tournament_id, now=now)
    if row.status != "ready":
        raise ApiError(409, "match_not_ready", "Only a ready match can be assigned.")
    schedule_match = next(
        schedule_match
        for schedule_match in context.schedule_matches
        if schedule_match.id == row.id
    )
    candidate = ScheduleMatch(
        id=schedule_match.id,
        division_priority=schedule_match.division_priority,
        ready_at=schedule_match.ready_at,
        player_ids=schedule_match.player_ids,
        status=schedule_match.status,
        started_at=schedule_match.started_at,
        completed_at=schedule_match.completed_at,
        is_bye=schedule_match.is_bye,
    )
    remaining = tuple(
        match for match in context.schedule_matches if match.id != row.id
    ) + (candidate,)
    queue = build_queue(
        remaining,
        context.schedule_courts,
        now=context.now,
        rest_minutes=context.tournament.rest_minutes,
        match_minutes=context.tournament.match_minutes,
        changeover_minutes=context.tournament.changeover_minutes,
    )
    item = next(item for item in queue if item.match.id == row.id)
    return row, context, item


def _require_assignable(item: QueueItem, context: _ScheduleContext) -> None:
    if item.can_assign:
        return
    if item.waiting_reason in {"player_busy", "player_resting"}:
        player_id = item.blocked_player_id
        if player_id is None:
            raise ApiError(
                409,
                "player_unavailable",
                "A player is unavailable for another match.",
            )
        player_name = context.player_names.get(player_id, "Player")
        available_at = item.available_at.isoformat() if item.available_at else None
        raise ApiError(
            409,
            "player_unavailable",
            f"{player_name} is unavailable for another match.",
            {
                "player_id": player_id,
                "player_name": player_name,
                "available_at": available_at,
            },
        )
    if item.waiting_reason == "assigned":
        raise ApiError(409, "match_already_assigned", "This match is already assigned.")
    raise ApiError(409, "court_busy", "No court is currently available.")


def _require_available_court(
    court_id: int,
    item: QueueItem,
    context: _ScheduleContext,
) -> None:
    court = next((court for court in context.courts if court.id == court_id), None)
    if court is None:
        raise ApiError(404, "court_not_found", "Court was not found.")
    if not court.is_available:
        raise ApiError(
            409,
            "court_unavailable",
            "This court is marked unavailable.",
            {"court_id": court.id},
        )
    if court_id not in item.available_court_ids:
        raise ApiError(
            409,
            "court_busy",
            "This court is assigned, occupied, or in changeover.",
            {"court_id": court.id},
        )


def _raise_queue_conflict(
    queue: tuple[QueueItem, ...],
    context: _ScheduleContext,
) -> NoReturn:
    if not queue:
        raise ApiError(409, "no_ready_matches", "No matches are ready to assign.")
    if queue[0].can_assign:
        raise ApiError(409, "schedule_changed", "The queue changed; retry assignment.")
    _require_assignable(queue[0], context)
    raise ApiError(409, "schedule_changed", "The queue changed; retry assignment.")


def _load_context(
    session: Session,
    tournament_id: int,
    *,
    now: datetime | None,
) -> _ScheduleContext:
    tournament = get_tournament(session, tournament_id)
    current_time = _as_utc(now or datetime.now(timezone.utc))
    divisions = tuple(
        session.scalars(
            select(Division)
            .where(Division.tournament_id == tournament_id)
            .order_by(Division.priority, Division.id)
        ).all()
    )
    division_by_id = {division.id: division for division in divisions}
    courts = tuple(
        session.scalars(
            select(Court)
            .where(Court.tournament_id == tournament_id)
            .order_by(Court.sort_order, Court.id)
        ).all()
    )
    matches = tuple(
        session.scalars(
            select(Match)
            .join(Division, Division.id == Match.division_id)
            .where(Division.tournament_id == tournament_id)
            .order_by(Match.id)
        ).all()
    )
    entry_ids = {
        entry_id
        for match in matches
        for entry_id in (match.entry_a_id, match.entry_b_id)
        if entry_id is not None
    }
    players_by_entry: dict[int, list[int]] = defaultdict(list)
    player_names: dict[int, str] = {}
    if entry_ids:
        player_rows = session.execute(
            select(
                EntryPlayer.entry_id,
                Player.id,
                Player.first_name,
                Player.last_name,
                Player.nickname,
            )
            .join(Player, Player.id == EntryPlayer.player_id)
            .where(EntryPlayer.entry_id.in_(entry_ids))
            .order_by(EntryPlayer.entry_id, EntryPlayer.slot)
        ).all()
        for entry_id, player_id, first_name, last_name, nickname in player_rows:
            players_by_entry[entry_id].append(player_id)
            player_names[player_id] = (
                nickname.strip()
                if nickname and nickname.strip()
                else f"{first_name} {last_name}".strip()
            )
    schedule_matches_list: list[ScheduleMatch] = []
    for match in matches:
        player_ids: set[int] = set()
        if match.entry_a_id is not None:
            player_ids.update(players_by_entry.get(match.entry_a_id, []))
        if match.entry_b_id is not None:
            player_ids.update(players_by_entry.get(match.entry_b_id, []))
        schedule_matches_list.append(
            ScheduleMatch(
                id=match.id,
                division_priority=division_by_id[match.division_id].priority,
                ready_at=_parse_datetime(match.ready_at or match.created_at),
                player_ids=tuple(sorted(player_ids)),
                status=match.status,
                court_id=match.court_id,
                started_at=(
                    _parse_datetime(match.started_at) if match.started_at else None
                ),
                completed_at=(
                    _parse_datetime(match.completed_at) if match.completed_at else None
                ),
                is_bye=match.is_bye,
            )
        )
    schedule_matches = tuple(schedule_matches_list)
    return _ScheduleContext(
        tournament=tournament,
        courts=courts,
        matches=matches,
        schedule_matches=schedule_matches,
        divisions=division_by_id,
        player_names=player_names,
        now=current_time,
    )


def _latest_changeover(matches: list[Match], context: _ScheduleContext) -> Match | None:
    candidates = [
        match
        for match in matches
        if match.status in {"completed", "forfeited"}
        and match.started_at is not None
        and match.completed_at is not None
        and _parse_datetime(match.completed_at)
        + timedelta(minutes=context.tournament.changeover_minutes)
        > context.now
    ]
    return (
        max(candidates, key=lambda match: _parse_datetime(match.completed_at))
        if candidates
        else None
    )


def _estimated_court_available_at(match: Match, context: _ScheduleContext) -> datetime:
    started_at = _parse_datetime(match.started_at) if match.started_at else context.now
    return max(
        context.now,
        started_at + timedelta(minutes=context.tournament.match_minutes),
    ) + timedelta(minutes=context.tournament.changeover_minutes)


def _assignment_snapshot(match: Match) -> dict[str, int | str | None]:
    return {
        "status": match.status,
        "court_id": match.court_id,
        "started_at": match.started_at,
    }


def _parse_closing_time(value: str | None) -> time | None:
    return time.fromisoformat(value) if value else None


def _parse_datetime(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    return _as_utc(parsed)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _timestamp(value: datetime) -> str:
    return value.isoformat(timespec="seconds")
