from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.errors import ApiError
from backend.app.models.division import Division
from backend.app.models.draw_draft import DrawDraft
from backend.app.models.entry import Entry
from backend.app.models.entry_player import EntryPlayer
from backend.app.models.player import Player
from backend.app.models.tournament import Tournament
from backend.app.services.audit_service import record_audit, utc_now
from backend.app.services.draw_service import reopen_locked_division_for_late_entry
from backend.app.services.tournament_service import get_division, get_tournament


def list_entries(session: Session, division_id: int) -> list[tuple[Entry, list[Player]]]:
    get_division(session, division_id)
    entries = list(
        session.scalars(
            select(Entry)
            .where(Entry.division_id == division_id)
            .order_by(Entry.id)
        ).all()
    )
    return [(entry, _players_for_entry(session, entry.id)) for entry in entries]


def get_entry_detail(session: Session, entry_id: int) -> tuple[Entry, list[Player]]:
    entry = _get_entry(session, entry_id)
    return entry, _players_for_entry(session, entry.id)


def add_entry(
    session: Session,
    division_id: int,
    player_ids: list[int],
    *,
    confirm: bool = False,
) -> tuple[Entry, list[Player]]:
    division = get_division(session, division_id)
    tournament = get_tournament(session, division.tournament_id)
    late_entry = division.status == "locked"
    if late_entry:
        if not confirm:
            raise ApiError(
                409,
                "confirmation_required",
                "Confirm before discarding and redrawing this division.",
            )
        reopen_locked_division_for_late_entry(session, division)
    else:
        _require_editable(session, tournament, division)
    if len(player_ids) != 2 or player_ids[0] == player_ids[1]:
        raise ApiError(
            422,
            "invalid_pair",
            "Each entry must contain exactly two different players.",
        )
    players = list(
        session.scalars(select(Player).where(Player.id.in_(player_ids))).all()
    )
    if len(players) != 2:
        raise ApiError(404, "player_not_found", "One or more players were not found.")
    if any(player.is_anonymized for player in players):
        raise ApiError(409, "player_anonymized", "An anonymized player cannot be entered.")
    _require_players_available_in_division(session, division.id, player_ids)
    player_by_id = {player.id: player for player in players}
    ordered_players = [player_by_id[player_id] for player_id in player_ids]
    now = utc_now()
    entry = Entry(
        division_id=division.id,
        display_name=_display_name(ordered_players),
        paid=False,
        status="active",
        withdrawn_at=None,
        random_tiebreak=None,
        created_at=now,
        updated_at=now,
    )
    session.add(entry)
    session.flush()
    for slot, player in enumerate(ordered_players, start=1):
        session.add(EntryPlayer(entry_id=entry.id, player_id=player.id, slot=slot))
    record_audit(
        session,
        action="late_entry_added" if late_entry else "entry_added",
        entity_type="entry",
        entity_id=entry.id,
        after={
            "division_id": division.id,
            "player_ids": player_ids,
            "paid": False,
        },
        tournament_id=tournament.id,
    )
    session.commit()
    session.refresh(entry)
    return entry, ordered_players


def update_entry(
    session: Session,
    entry_id: int,
    updates: dict[str, object],
) -> tuple[Entry, list[Player]]:
    entry = _get_entry(session, entry_id)
    division = get_division(session, entry.division_id)
    tournament = get_tournament(session, division.tournament_id)
    _require_editable(session, tournament, division)
    before = _entry_snapshot(session, entry)
    for field, value in updates.items():
        if field == "display_name" and isinstance(value, str):
            value = value.strip()
            if not value:
                raise ApiError(422, "invalid_display_name", "Pair name cannot be blank.")
        setattr(entry, field, value)
    entry.updated_at = utc_now()
    session.flush()
    record_audit(
        session,
        action="entry_updated",
        entity_type="entry",
        entity_id=entry.id,
        before=before,
        after=_entry_snapshot(session, entry),
        tournament_id=tournament.id,
    )
    session.commit()
    session.refresh(entry)
    return entry, _players_for_entry(session, entry.id)


def replace_entry_player(
    session: Session,
    entry_id: int,
    player_id: int,
    slot: int,
) -> tuple[Entry, list[Player]]:
    entry = _get_entry(session, entry_id)
    division = get_division(session, entry.division_id)
    tournament = get_tournament(session, division.tournament_id)
    _require_editable(session, tournament, division)
    current_players = _players_for_entry(session, entry.id)
    replacement = session.get(Player, player_id)
    if replacement is None:
        raise ApiError(404, "player_not_found", "Replacement player was not found.")
    if replacement.is_anonymized:
        raise ApiError(
            409,
            "player_anonymized",
            "An anonymized player cannot be entered.",
        )
    if any(player.id == replacement.id for player in current_players):
        raise ApiError(
            409,
            "duplicate_entry_player",
            "The player is already part of this pair.",
        )
    _require_players_available_in_division(session, division.id, [player_id])
    before = _entry_snapshot(session, entry)
    old_member = session.get(EntryPlayer, (entry.id, slot))
    if old_member is None:
        raise ApiError(
            409,
            "invalid_entry",
            "The pair does not have a player in that slot to replace.",
        )
    before["replaced_player_id"] = old_member.player_id
    old_member.player_id = replacement.id
    entry.updated_at = utc_now()
    session.flush()
    players = _players_for_entry(session, entry.id)
    entry.display_name = _display_name(players)
    record_audit(
        session,
        action="entry_replaced",
        entity_type="entry",
        entity_id=entry.id,
        before=before,
        after=_entry_snapshot(session, entry),
        tournament_id=tournament.id,
    )
    session.commit()
    session.refresh(entry)
    return entry, _players_for_entry(session, entry.id)


def remove_entry(session: Session, entry_id: int) -> None:
    entry = _get_entry(session, entry_id)
    division = get_division(session, entry.division_id)
    tournament = get_tournament(session, division.tournament_id)
    _require_editable(session, tournament, division)
    before = _entry_snapshot(session, entry)
    record_audit(
        session,
        action="entry_removed",
        entity_type="entry",
        entity_id=entry.id,
        before=before,
        after=None,
        tournament_id=tournament.id,
    )
    session.delete(entry)
    session.commit()


def _get_entry(session: Session, entry_id: int) -> Entry:
    entry = session.get(Entry, entry_id)
    if entry is None:
        raise ApiError(404, "entry_not_found", "Pair entry was not found.")
    return entry


def _players_for_entry(session: Session, entry_id: int) -> list[Player]:
    return list(
        session.scalars(
            select(Player)
            .join(EntryPlayer, EntryPlayer.player_id == Player.id)
            .where(EntryPlayer.entry_id == entry_id)
            .order_by(EntryPlayer.slot)
        ).all()
    )


def _require_players_available_in_division(
    session: Session,
    division_id: int,
    player_ids: list[int],
) -> None:
    duplicate = session.scalar(
        select(Player.id)
        .join(EntryPlayer, EntryPlayer.player_id == Player.id)
        .join(Entry, Entry.id == EntryPlayer.entry_id)
        .where(
            Entry.division_id == division_id,
            Player.id.in_(player_ids),
        )
        .limit(1)
    )
    if duplicate is not None:
        raise ApiError(
            409,
            "player_already_entered",
            "A player can only appear once in a division.",
            {"player_id": duplicate},
        )


def _require_editable(
    session: Session,
    tournament: Tournament,
    division: Division,
) -> None:
    if tournament.status not in {"draft", "registration"} or division.status != "setup":
        raise ApiError(
            409,
            "entries_locked",
            "Pairs can only be changed before the division is locked.",
        )
    active_draw = session.scalar(
        select(DrawDraft.id)
        .where(
            DrawDraft.division_id == division.id,
            DrawDraft.status.in_(("in_progress", "complete")),
        )
        .limit(1)
    )
    if active_draw is not None:
        raise ApiError(
            409,
            "draw_in_progress",
            "Discard or finish the draw before changing division entries.",
        )


def _display_name(players: list[Player]) -> str:
    return " / ".join(player.last_name for player in players)


def _entry_snapshot(session: Session, entry: Entry) -> dict[str, object]:
    return {
        "division_id": entry.division_id,
        "paid": entry.paid,
        "status": entry.status,
        "player_ids": [
            row.player_id
            for row in session.scalars(
                select(EntryPlayer)
                .where(EntryPlayer.entry_id == entry.id)
                .order_by(EntryPlayer.slot)
            ).all()
        ],
    }
