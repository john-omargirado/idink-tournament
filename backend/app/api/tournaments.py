from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from backend.app.api.dependencies import (
    get_event_publisher,
    get_session,
    require_organizer,
)
from backend.app.models.court import Court
from backend.app.models.division import Division
from backend.app.models.division_round_rule import DivisionRoundRule
from backend.app.models.tournament import Tournament
from backend.app.schemas.tournament import (
    CourtListReplace,
    CourtResponse,
    CourtUpdate,
    DivisionCreate,
    DivisionResponse,
    DivisionUpdate,
    FormatSuggestion,
    RoundRuleResponse,
    RoundRuleUpdate,
    TournamentCreate,
    TournamentResponse,
    TournamentUpdate,
)
from backend.app.services import tournament_service as service
from backend.app.services.event_publisher import EventPublisher

router = APIRouter(
    tags=["tournaments"],
    dependencies=[Depends(require_organizer)],
)


@router.get("/api/tournaments", response_model=list[TournamentResponse])
def tournaments_list(session: Session = Depends(get_session)) -> list[Tournament]:
    return service.list_tournaments(session)


@router.post(
    "/api/tournaments",
    response_model=TournamentResponse,
    status_code=201,
)
def tournaments_create(
    payload: TournamentCreate,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> Tournament:
    tournament = service.create_tournament(session, payload)
    publisher.publish("tournament_updated", {"tournament_id": tournament.id})
    return tournament


@router.get(
    "/api/tournaments/{tournament_id}",
    response_model=TournamentResponse,
)
def tournaments_detail(
    tournament_id: int,
    session: Session = Depends(get_session),
) -> Tournament:
    return service.get_tournament(session, tournament_id)


@router.patch(
    "/api/tournaments/{tournament_id}",
    response_model=TournamentResponse,
)
def tournaments_update(
    tournament_id: int,
    payload: TournamentUpdate,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> Tournament:
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        return service.get_tournament(session, tournament_id)
    tournament = service.update_tournament(session, tournament_id, updates)
    publisher.publish("tournament_updated", {"tournament_id": tournament.id})
    return tournament


@router.post(
    "/api/tournaments/{tournament_id}/activate",
    response_model=TournamentResponse,
)
def tournaments_activate(
    tournament_id: int,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> Tournament:
    tournament = service.activate_tournament(session, tournament_id)
    publisher.publish("tournament_updated", {"tournament_id": tournament.id})
    return tournament


@router.post(
    "/api/tournaments/{tournament_id}/duplicate",
    response_model=TournamentResponse,
    status_code=201,
)
def tournaments_duplicate(
    tournament_id: int,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> Tournament:
    tournament = service.duplicate_tournament(session, tournament_id)
    publisher.publish("tournament_updated", {"tournament_id": tournament.id})
    return tournament


@router.get(
    "/api/tournaments/{tournament_id}/courts",
    response_model=list[CourtResponse],
)
def courts_list(
    tournament_id: int,
    session: Session = Depends(get_session),
) -> list[Court]:
    return service.list_courts(session, tournament_id)


@router.put(
    "/api/tournaments/{tournament_id}/courts",
    response_model=list[CourtResponse],
)
def courts_replace(
    tournament_id: int,
    payload: CourtListReplace,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> list[Court]:
    courts = service.replace_courts(
        session,
        tournament_id,
        [(court.name, court.is_available) for court in payload.courts],
    )
    publisher.publish("court_updated", {"tournament_id": tournament_id})
    return courts


@router.patch("/api/courts/{court_id}", response_model=CourtResponse)
def court_availability_update(
    court_id: int,
    payload: CourtUpdate,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> Court:
    court = service.update_court_availability(
        session,
        court_id,
        is_available=payload.is_available,
    )
    publisher.publish(
        "court_updated",
        {
            "tournament_id": court.tournament_id,
            "court_id": court.id,
            "is_available": court.is_available,
        },
    )
    return court


@router.get(
    "/api/tournaments/{tournament_id}/divisions",
    response_model=list[DivisionResponse],
)
def divisions_list(
    tournament_id: int,
    session: Session = Depends(get_session),
) -> list[Division]:
    return service.list_divisions(session, tournament_id)


@router.post(
    "/api/tournaments/{tournament_id}/divisions",
    response_model=DivisionResponse,
    status_code=201,
)
def divisions_create(
    tournament_id: int,
    payload: DivisionCreate,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> Division:
    division = service.create_division(session, tournament_id, payload)
    publisher.publish(
        "tournament_updated",
        {"tournament_id": tournament_id, "division_id": division.id},
    )
    return division


@router.patch(
    "/api/divisions/{division_id}",
    response_model=DivisionResponse,
)
def divisions_update(
    division_id: int,
    payload: DivisionUpdate,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> Division:
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        return service.get_division(session, division_id)
    division = service.update_division(session, division_id, updates)
    publisher.publish(
        "tournament_updated",
        {"tournament_id": division.tournament_id, "division_id": division.id},
    )
    return division


@router.delete("/api/divisions/{division_id}", status_code=204)
def divisions_delete(
    division_id: int,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> Response:
    division = service.get_division(session, division_id)
    service.delete_division(session, division_id)
    publisher.publish(
        "tournament_updated",
        {"tournament_id": division.tournament_id, "division_id": division.id},
    )
    return Response(status_code=204)


@router.get(
    "/api/divisions/{division_id}/format-suggestion",
    response_model=FormatSuggestion,
)
def divisions_format_suggestion(
    division_id: int,
    session: Session = Depends(get_session),
) -> dict[str, object]:
    return service.suggest_format(session, division_id)


@router.get(
    "/api/divisions/{division_id}/round-rules",
    response_model=list[RoundRuleResponse],
)
def divisions_round_rules(
    division_id: int,
    session: Session = Depends(get_session),
) -> list[DivisionRoundRule]:
    return service.list_round_rules(session, division_id)


@router.put(
    "/api/divisions/{division_id}/round-rules",
    response_model=list[RoundRuleResponse],
)
def divisions_replace_round_rules(
    division_id: int,
    payload: RoundRuleUpdate,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> list[DivisionRoundRule]:
    rules = service.replace_round_rules(
        session,
        division_id,
        [rule.model_dump() for rule in payload.rules],
    )
    division = service.get_division(session, division_id)
    publisher.publish(
        "tournament_updated",
        {"tournament_id": division.tournament_id, "division_id": division.id},
    )
    return rules
