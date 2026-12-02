from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.api.dependencies import (
    get_event_publisher,
    get_session,
    require_organizer,
)
from backend.app.schemas.matches import MatchResponse
from backend.app.schemas.scheduling import (
    CourtAssignmentInput,
    CourtStatusResponse,
    MatchStartInput,
    QueueAssignmentInput,
    ScheduleEstimateResponse,
    ScheduleQueueResponse,
)
from backend.app.services import scheduling_service
from backend.app.services.event_publisher import EventPublisher

public_router = APIRouter(tags=["scheduling"])
organizer_router = APIRouter(
    tags=["scheduling"],
    dependencies=[Depends(require_organizer)],
)


@public_router.get(
    "/api/tournaments/{tournament_id}/queue",
    response_model=ScheduleQueueResponse,
)
def schedule_queue_get(
    tournament_id: int,
    session: Session = Depends(get_session),
) -> ScheduleQueueResponse:
    return scheduling_service.get_queue(session, tournament_id)


@public_router.get(
    "/api/tournaments/{tournament_id}/schedule/estimate",
    response_model=ScheduleEstimateResponse,
)
def schedule_estimate_get(
    tournament_id: int,
    session: Session = Depends(get_session),
) -> ScheduleEstimateResponse:
    return scheduling_service.get_schedule_estimate(session, tournament_id)


@public_router.get(
    "/api/tournaments/{tournament_id}/courts/status",
    response_model=list[CourtStatusResponse],
)
def court_status_get(
    tournament_id: int,
    session: Session = Depends(get_session),
) -> list[CourtStatusResponse]:
    return scheduling_service.get_court_status(session, tournament_id)


@organizer_router.post(
    "/api/tournaments/{tournament_id}/queue/assign",
    response_model=MatchResponse,
)
def queue_assign(
    tournament_id: int,
    payload: QueueAssignmentInput | None = None,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> MatchResponse:
    match = scheduling_service.assign_next(
        session,
        tournament_id,
        court_id=payload.court_id if payload else None,
    )
    _publish_schedule_change(publisher, match, tournament_id, "assigned")
    return match


@organizer_router.put(
    "/api/matches/{match_id}/court",
    response_model=MatchResponse,
)
def match_court_assign(
    match_id: int,
    payload: CourtAssignmentInput,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> MatchResponse:
    match = scheduling_service.assign_match(
        session,
        match_id,
        payload.court_id,
    )
    _publish_schedule_change(publisher, match, None, "court_changed")
    return match


@organizer_router.post(
    "/api/matches/{match_id}/start",
    response_model=MatchResponse,
)
def match_start(
    match_id: int,
    payload: MatchStartInput,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> MatchResponse:
    match = scheduling_service.start_match(
        session,
        match_id,
        payload.court_id,
    )
    _publish_schedule_change(publisher, match, None, "started")
    return match


def _publish_schedule_change(
    publisher: EventPublisher,
    match: MatchResponse,
    tournament_id: int | None,
    action: str,
) -> None:
    event_scope: dict[str, object] = (
        {"tournament_id": tournament_id}
        if tournament_id is not None
        else {"division_id": match.division_id}
    )
    publisher.publish(
        "match_updated",
        {
            "match_id": match.id,
            "division_id": match.division_id,
            "action": action,
        },
    )
    publisher.publish("queue_updated", event_scope)
    publisher.publish(
        "court_updated",
        {**event_scope, "court_id": match.court_id},
    )
