from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.api.dependencies import (
    get_event_publisher,
    get_session,
    require_organizer,
)
from backend.app.schemas.draw import DrawConfirm
from backend.app.schemas.matches import (
    EditPreviewResponse,
    ForfeitInput,
    MatchResponse,
    PoolResponse,
    RetireInput,
    ScoreEditInput,
    ScoreInput,
    StandingResponse,
)
from backend.app.services import match_service
from backend.app.services.event_publisher import EventPublisher

public_router = APIRouter(tags=["matches"])
organizer_router = APIRouter(
    tags=["matches"],
    dependencies=[Depends(require_organizer)],
)


@public_router.get(
    "/api/divisions/{division_id}/pools",
    response_model=list[PoolResponse],
)
def pools_list(
    division_id: int,
    session: Session = Depends(get_session),
) -> list[PoolResponse]:
    return match_service.list_pools(session, division_id)


@public_router.get(
    "/api/divisions/{division_id}/standings",
    response_model=list[StandingResponse],
)
def standings_list(
    division_id: int,
    session: Session = Depends(get_session),
) -> list[StandingResponse]:
    return match_service.get_standings(session, division_id)


@public_router.get(
    "/api/divisions/{division_id}/bracket",
    response_model=list[MatchResponse],
)
def bracket_get(
    division_id: int,
    session: Session = Depends(get_session),
) -> list[MatchResponse]:
    return match_service.get_bracket(session, division_id)


@public_router.get(
    "/api/divisions/{division_id}/matches",
    response_model=list[MatchResponse],
)
def division_matches(
    division_id: int,
    stage: Literal["pool", "knockout", "third_place"] | None = None,
    status: Literal[
        "pending",
        "ready",
        "in_progress",
        "completed",
        "forfeited",
    ]
    | None = None,
    session: Session = Depends(get_session),
) -> list[MatchResponse]:
    return match_service.list_matches(
        session,
        division_id,
        stage=stage,
        status=status,
    )


@public_router.get("/api/matches/{match_id}", response_model=MatchResponse)
def match_get(
    match_id: int,
    session: Session = Depends(get_session),
) -> MatchResponse:
    return match_service.get_match(session, match_id)


@organizer_router.post(
    "/api/matches/{match_id}/score",
    response_model=MatchResponse,
)
def match_score(
    match_id: int,
    payload: ScoreInput,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> MatchResponse:
    match = match_service.enter_score(session, match_id, payload.games)
    _publish_match_update(publisher, match, "score")
    return match


@organizer_router.post(
    "/api/matches/{match_id}/edit-score/preview",
    response_model=EditPreviewResponse,
)
def match_score_edit_preview(
    match_id: int,
    payload: ScoreInput,
    session: Session = Depends(get_session),
) -> EditPreviewResponse:
    return match_service.preview_score_edit(session, match_id, payload.games)


@organizer_router.put(
    "/api/matches/{match_id}/score",
    response_model=MatchResponse,
)
def match_score_edit(
    match_id: int,
    payload: ScoreEditInput,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> MatchResponse:
    match, affected_ids = match_service.edit_score(
        session,
        match_id,
        payload.games,
        confirm_recompute=payload.confirm_recompute,
    )
    _publish_match_update(
        publisher,
        match,
        "score_edit",
        affected_match_ids=list(affected_ids),
    )
    return match


@organizer_router.post(
    "/api/matches/{match_id}/forfeit",
    response_model=MatchResponse,
)
def match_forfeit(
    match_id: int,
    payload: ForfeitInput,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> MatchResponse:
    match = match_service.record_forfeit(
        session,
        match_id,
        payload.forfeit_by_entry_id,
    )
    _publish_match_update(publisher, match, "forfeit")
    return match


@organizer_router.post(
    "/api/matches/{match_id}/retire",
    response_model=MatchResponse,
)
def match_retire(
    match_id: int,
    payload: RetireInput,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> MatchResponse:
    match = match_service.retire_match(
        session,
        match_id,
        payload.retiring_entry_id,
        payload.games,
    )
    _publish_match_update(publisher, match, "retirement")
    return match


@organizer_router.post("/api/entries/{entry_id}/withdraw", status_code=204)
def entry_withdraw(
    entry_id: int,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> None:
    affected_match_ids = match_service.withdraw_entry(session, entry_id)
    publisher.publish(
        "match_updated",
        {"entry_id": entry_id, "affected_match_ids": list(affected_match_ids)},
    )
    publisher.publish("standings_updated", {"entry_id": entry_id})


@organizer_router.post(
    "/api/divisions/{division_id}/knockout/generate",
    response_model=list[MatchResponse],
)
def knockout_generate(
    division_id: int,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> list[MatchResponse]:
    match_service.generate_knockout(session, division_id)
    publisher.publish("match_updated", {"division_id": division_id, "stage": "knockout"})
    publisher.publish("standings_updated", {"division_id": division_id})
    return match_service.get_bracket(session, division_id)


@organizer_router.post("/api/divisions/{division_id}/unlock", status_code=204)
def division_unlock(
    division_id: int,
    payload: DrawConfirm,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> None:
    match_service.unlock_division(
        session,
        division_id,
        confirm=payload.confirm,
    )
    publisher.publish("tournament_updated", {"division_id": division_id, "status": "setup"})
    publisher.publish("draw_step", {"division_id": division_id, "discarded": True})


def _publish_match_update(
    publisher: EventPublisher,
    match: MatchResponse,
    action: str,
    **details: object,
) -> None:
    publisher.publish(
        "match_updated",
        {
            "match_id": match.id,
            "division_id": match.division_id,
            "action": action,
            **details,
        },
    )
    publisher.publish("standings_updated", {"division_id": match.division_id})
