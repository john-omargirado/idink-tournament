from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from backend.app.api.dependencies import (
    get_event_publisher,
    get_session,
    require_organizer,
)
from backend.app.models.entry import Entry
from backend.app.models.player import Player
from backend.app.schemas.entry import (
    EntryCreate,
    EntryPlayerResponse,
    EntryReplacePlayer,
    EntryResponse,
    EntryUpdate,
)
from backend.app.services import entry_service as service
from backend.app.services.event_publisher import EventPublisher

router = APIRouter(
    tags=["entries"],
    dependencies=[Depends(require_organizer)],
)


def _entry_response(entry: Entry, players: list[Player]) -> EntryResponse:
    return EntryResponse(
        id=entry.id,
        division_id=entry.division_id,
        display_name=entry.display_name,
        paid=entry.paid,
        status=entry.status,
        players=[
            EntryPlayerResponse(
                id=player.id,
                first_name=player.first_name,
                last_name=player.last_name,
                nickname=player.nickname,
                gender=player.gender,
                skill_level=player.skill_level,
            )
            for player in players
        ],
        created_at=entry.created_at,
        updated_at=entry.updated_at,
    )


@router.get(
    "/api/divisions/{division_id}/entries",
    response_model=list[EntryResponse],
)
def entries_list(
    division_id: int,
    session: Session = Depends(get_session),
) -> list[EntryResponse]:
    return [
        _entry_response(entry, players)
        for entry, players in service.list_entries(session, division_id)
    ]


@router.post(
    "/api/divisions/{division_id}/entries",
    response_model=EntryResponse,
    status_code=201,
)
def entries_create(
    division_id: int,
    payload: EntryCreate,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> EntryResponse:
    entry, players = service.add_entry(
        session,
        division_id,
        payload.player_ids,
        confirm=payload.confirm,
    )
    publisher.publish(
        "tournament_updated",
        {"division_id": division_id, "entry_id": entry.id},
    )
    return _entry_response(entry, players)


@router.patch("/api/entries/{entry_id}", response_model=EntryResponse)
def entries_update(
    entry_id: int,
    payload: EntryUpdate,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> EntryResponse:
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        entry, players = service.get_entry_detail(session, entry_id)
        return _entry_response(entry, players)
    entry, players = service.update_entry(session, entry_id, updates)
    publisher.publish(
        "tournament_updated",
        {"division_id": entry.division_id, "entry_id": entry.id},
    )
    return _entry_response(entry, players)


@router.post(
    "/api/entries/{entry_id}/replace-player",
    response_model=EntryResponse,
)
def entries_replace_player(
    entry_id: int,
    payload: EntryReplacePlayer,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> EntryResponse:
    entry, players = service.replace_entry_player(
        session,
        entry_id,
        payload.player_id,
        payload.slot,
    )
    publisher.publish(
        "tournament_updated",
        {"division_id": entry.division_id, "entry_id": entry.id},
    )
    return _entry_response(entry, players)


@router.delete("/api/entries/{entry_id}", status_code=204)
def entries_delete(
    entry_id: int,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> Response:
    entry, _players = service.get_entry_detail(session, entry_id)
    division_id = entry.division_id
    service.remove_entry(session, entry_id)
    publisher.publish("tournament_updated", {"division_id": division_id})
    return Response(status_code=204)
