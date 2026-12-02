from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.api.dependencies import (
    get_event_publisher,
    get_session,
    require_organizer,
)
from backend.app.schemas.draw import (
    DivisionLockResponse,
    DrawAdjust,
    DrawConfirm,
    DrawProgress,
    DrawStepResponse,
)
from backend.app.services import draw_service
from backend.app.services.event_publisher import EventPublisher

router = APIRouter(
    tags=["draws"],
    dependencies=[Depends(require_organizer)],
)


@router.post(
    "/api/divisions/{division_id}/draw/start",
    response_model=DrawProgress,
)
def draw_start(
    division_id: int,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> DrawProgress:
    progress = draw_service.start_draw(session, division_id)
    publisher.publish(
        "draw_step",
        {"division_id": division_id, "draft_id": progress.draft_id, "revealed_count": 0},
    )
    return progress


@router.get(
    "/api/divisions/{division_id}/draw",
    response_model=DrawProgress,
)
def draw_get(
    division_id: int,
    session: Session = Depends(get_session),
) -> DrawProgress:
    return draw_service.get_draw(session, division_id)


@router.post(
    "/api/divisions/{division_id}/draw/reveal-next",
    response_model=DrawStepResponse,
)
def draw_reveal_next(
    division_id: int,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> DrawStepResponse:
    step = draw_service.reveal_next(session, division_id)
    publisher.publish(
        "draw_step",
        {
            "division_id": division_id,
            "step": step.step,
            "entry_id": step.entry.id,
            "pool_index": step.pool_index,
        },
    )
    return step


@router.post(
    "/api/divisions/{division_id}/draw/reveal-all",
    response_model=DrawProgress,
)
def draw_reveal_all(
    division_id: int,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> DrawProgress:
    before = draw_service.get_draw(session, division_id)
    progress = draw_service.reveal_all(session, division_id)
    for step in progress.steps[before.revealed_count :]:
        publisher.publish(
            "draw_step",
            {
                "division_id": division_id,
                "step": step.step,
                "entry_id": step.entry.id,
                "pool_index": step.pool_index,
            },
        )
    return progress


@router.post(
    "/api/divisions/{division_id}/draw/restart",
    response_model=DrawProgress,
)
def draw_restart(
    division_id: int,
    payload: DrawConfirm,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> DrawProgress:
    progress = draw_service.restart_draw(
        session,
        division_id,
        confirm=payload.confirm,
    )
    publisher.publish(
        "draw_step",
        {"division_id": division_id, "draft_id": progress.draft_id, "revealed_count": 0},
    )
    return progress


@router.put(
    "/api/divisions/{division_id}/draw/adjust",
    response_model=DrawProgress,
)
def draw_adjust(
    division_id: int,
    payload: DrawAdjust,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> DrawProgress:
    progress = draw_service.adjust_draw(session, division_id, payload.pools)
    publisher.publish(
        "draw_step",
        {"division_id": division_id, "draft_id": progress.draft_id, "adjusted": True},
    )
    return progress


@router.post(
    "/api/divisions/{division_id}/lock",
    response_model=DivisionLockResponse,
)
def division_lock(
    division_id: int,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> DivisionLockResponse:
    locked_id, status, match_count = draw_service.lock_division(
        session,
        division_id,
    )
    publisher.publish(
        "tournament_updated",
        {"division_id": locked_id, "status": status},
    )
    publisher.publish(
        "standings_updated",
        {"division_id": locked_id},
    )
    return DivisionLockResponse(
        division_id=locked_id,
        status=status,
        match_count=match_count,
    )
