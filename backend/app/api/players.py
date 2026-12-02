import csv
import io

from fastapi import APIRouter, Body, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from backend.app.api.dependencies import get_session, require_organizer
from backend.app.models.player import Player
from backend.app.schemas.player import (
    PlayerCreate,
    PlayerImportCommit,
    PlayerImportPreview,
    PlayerImportResult,
    PlayerPage,
    PlayerResponse,
    PlayerUpdate,
)
from backend.app.services.player_service import (
    CSV_HEADERS,
    PLAYER_PAGE_SIZE,
    anonymize_player,
    commit_player_import,
    create_player,
    get_player,
    list_players,
    preview_player_csv,
    update_player,
)

router = APIRouter(
    prefix="/api/players",
    tags=["players"],
    dependencies=[Depends(require_organizer)],
)


@router.get("/import/template")
def player_import_template() -> StreamingResponse:
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(CSV_HEADERS)
    writer.writerow(["Alex", "Santos", "", "male", "novice", "", "", ""])
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="players-template.csv"'},
    )


@router.post("/import/preview", response_model=PlayerImportPreview)
def player_import_preview(
    content: str = Body(media_type="text/csv"),
    session: Session = Depends(get_session),
) -> dict[str, object]:
    return preview_player_csv(session, content)


@router.post("/import/commit", response_model=PlayerImportResult)
def player_import_commit(
    payload: PlayerImportCommit,
    session: Session = Depends(get_session),
) -> PlayerImportResult:
    players = commit_player_import(session, payload.rows)
    return PlayerImportResult(created=len(players), players=players)


@router.get("", response_model=PlayerPage)
def search_players(
    q: str | None = Query(default=None, max_length=120),
    skill: str | None = Query(default=None, max_length=64),
    gender: str | None = Query(default=None, pattern=r"^(male|female)$"),
    page: int = Query(default=1, ge=1),
    session: Session = Depends(get_session),
) -> PlayerPage:
    items, total = list_players(
        session,
        query=q,
        skill=skill,
        gender=gender,
        page=page,
    )
    return PlayerPage(items=items, page=page, page_size=PLAYER_PAGE_SIZE, total=total)


@router.post("", response_model=PlayerResponse, status_code=201)
def add_player(
    payload: PlayerCreate,
    session: Session = Depends(get_session),
) -> Player:
    return create_player(session, payload)


@router.get("/{player_id}", response_model=PlayerResponse)
def player_detail(
    player_id: int,
    session: Session = Depends(get_session),
) -> Player:
    return get_player(session, player_id)


@router.patch("/{player_id}", response_model=PlayerResponse)
def edit_player(
    player_id: int,
    payload: PlayerUpdate,
    session: Session = Depends(get_session),
) -> Player:
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        return get_player(session, player_id)
    return update_player(session, player_id, updates)


@router.delete("/{player_id}", response_model=PlayerResponse)
def delete_player(
    player_id: int,
    session: Session = Depends(get_session),
) -> Player:
    return anonymize_player(session, player_id)
