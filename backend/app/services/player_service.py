import csv
import io
from collections.abc import Sequence

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from pydantic import ValidationError

from backend.app.api.errors import ApiError
from backend.app.models.division import Division
from backend.app.models.entry import Entry
from backend.app.models.entry_player import EntryPlayer
from backend.app.models.player import Player
from backend.app.models.skill_level import SkillLevel
from backend.app.services.audit_service import record_audit, utc_now
from backend.app.schemas.player import PlayerCreate, PlayerFields

PLAYER_PAGE_SIZE = 50
CSV_MAX_BYTES = 5 * 1024 * 1024
CSV_MAX_ROWS = 1000
CSV_REQUIRED_HEADERS = {"first_name", "last_name", "gender", "skill_level"}
CSV_HEADERS = (
    "first_name",
    "last_name",
    "nickname",
    "gender",
    "skill_level",
    "phone",
    "birth_year",
    "notes",
)


def create_player(session: Session, data: PlayerCreate) -> Player:
    _require_skill_level(session, data.skill_level)
    now = utc_now()
    player = Player(
        **data.model_dump(),
        is_anonymized=False,
        anonymized_at=None,
        created_at=now,
        updated_at=now,
    )
    session.add(player)
    session.flush()
    record_audit(
        session,
        action="player_created",
        entity_type="player",
        entity_id=player.id,
        after={"created": True, "skill_level": player.skill_level},
    )
    session.commit()
    session.refresh(player)
    return player


def list_players(
    session: Session,
    *,
    query: str | None,
    skill: str | None,
    gender: str | None,
    page: int,
) -> tuple[list[Player], int]:
    statement = select(Player).where(Player.is_anonymized.is_(False))
    count_statement = select(func.count()).select_from(Player).where(
        Player.is_anonymized.is_(False)
    )
    if query:
        pattern = f"%{query.strip()}%"
        match = or_(
            Player.first_name.ilike(pattern),
            Player.last_name.ilike(pattern),
            Player.nickname.ilike(pattern),
        )
        statement = statement.where(match)
        count_statement = count_statement.where(match)
    if skill:
        statement = statement.where(Player.skill_level == skill)
        count_statement = count_statement.where(Player.skill_level == skill)
    if gender:
        statement = statement.where(Player.gender == gender)
        count_statement = count_statement.where(Player.gender == gender)
    total = int(session.scalar(count_statement) or 0)
    items = list(
        session.scalars(
            statement.order_by(Player.last_name, Player.first_name, Player.id)
            .offset((page - 1) * PLAYER_PAGE_SIZE)
            .limit(PLAYER_PAGE_SIZE)
        ).all()
    )
    return items, total


def get_player(session: Session, player_id: int) -> Player:
    player = session.get(Player, player_id)
    if player is None:
        raise ApiError(404, "player_not_found", "Player was not found.")
    return player


def update_player(
    session: Session,
    player_id: int,
    updates: dict[str, object],
) -> Player:
    player = get_player(session, player_id)
    if player.is_anonymized:
        raise ApiError(409, "player_anonymized", "An anonymized player cannot be edited.")
    before_fields = set(updates)
    if any(
        field in updates and updates[field] is None
        for field in ("first_name", "last_name", "gender", "skill_level")
    ):
        raise ApiError(422, "invalid_player", "Required player fields cannot be null.")
    if "skill_level" in updates:
        _require_skill_level(session, str(updates["skill_level"]))
    for field, value in updates.items():
        if field in {"first_name", "last_name"} and isinstance(value, str):
            value = value.strip()
            if not value:
                raise ApiError(422, "invalid_name", "Name fields cannot be blank.")
        if field in {"nickname", "phone", "notes"} and isinstance(value, str):
            value = value.strip() or None
        setattr(player, field, value)
    player.updated_at = utc_now()
    session.flush()
    record_audit(
        session,
        action="player_updated",
        entity_type="player",
        entity_id=player.id,
        before={"fields": sorted(before_fields)},
        after={"fields": sorted(before_fields)},
    )
    session.commit()
    session.refresh(player)
    return player


def anonymize_player(session: Session, player_id: int) -> Player:
    player = get_player(session, player_id)
    if player.is_anonymized:
        return player
    was_anonymized = player.is_anonymized
    player.first_name = "Deleted"
    player.last_name = "Player"
    player.nickname = None
    player.phone = None
    player.birth_year = None
    player.notes = None
    player.is_anonymized = True
    player.anonymized_at = utc_now()
    player.updated_at = player.anonymized_at
    session.flush()
    entries = session.scalars(
        select(Entry)
        .join(EntryPlayer, EntryPlayer.entry_id == Entry.id)
        .where(EntryPlayer.player_id == player.id)
    ).all()
    for entry in entries:
        member_players = session.scalars(
            select(Player)
            .join(EntryPlayer, EntryPlayer.player_id == Player.id)
            .where(EntryPlayer.entry_id == entry.id)
            .order_by(EntryPlayer.slot)
        ).all()
        entry.display_name = " / ".join(
            member.last_name for member in member_players
        )
        entry.updated_at = player.updated_at
        division = session.get(Division, entry.division_id)
        record_audit(
            session,
            action="entry_display_name_updated",
            entity_type="entry",
            entity_id=entry.id,
            before={"pair_label_updated": False},
            after={"pair_label_updated": True},
            tournament_id=division.tournament_id if division is not None else None,
        )
    record_audit(
        session,
        action="player_anonymized",
        entity_type="player",
        entity_id=player.id,
        before={"is_anonymized": was_anonymized},
        after={"is_anonymized": player.is_anonymized},
    )
    session.commit()
    session.refresh(player)
    return player


def replace_skill_levels(
    session: Session,
    levels: Sequence[tuple[str, str]],
) -> list[SkillLevel]:
    keys = [key for key, _label in levels]
    if len(set(keys)) != len(keys):
        raise ApiError(422, "duplicate_skill_level", "Skill-level keys must be unique.")

    existing = {row.key: row for row in session.scalars(select(SkillLevel)).all()}
    removed_keys = set(existing) - set(keys)
    for key in removed_keys:
        player_uses = session.scalar(
            select(func.count()).select_from(Player).where(Player.skill_level == key)
        )
        division_uses = session.scalar(
            select(func.count()).select_from(Division).where(Division.skill_level == key)
        )
        if player_uses or division_uses:
            raise ApiError(
                409,
                "skill_level_in_use",
                f"Skill level '{key}' is still used by a player or division.",
            )

    before = [
        {"key": row.key, "label": row.label, "sort_order": row.sort_order}
        for row in sorted(existing.values(), key=lambda item: item.sort_order)
    ]
    for key, row in existing.items():
        if key not in keys:
            session.delete(row)
    for order, (key, label) in enumerate(levels, start=1):
        row = existing.get(key)
        if row is None:
            session.add(SkillLevel(key=key, label=label, sort_order=order))
        else:
            row.label = label
            row.sort_order = order
    record_audit(
        session,
        action="skill_levels_replaced",
        entity_type="skill_level",
        entity_id=None,
        before={"levels": before},
        after={
            "levels": [
                {"key": key, "label": label, "sort_order": order}
                for order, (key, label) in enumerate(levels, start=1)
            ]
        },
    )
    session.commit()
    return list(
        session.scalars(select(SkillLevel).order_by(SkillLevel.sort_order)).all()
    )


def preview_player_csv(session: Session, content: str) -> dict[str, object]:
    if len(content.encode("utf-8")) > CSV_MAX_BYTES:
        return {"rows": [], "file_errors": ["CSV file exceeds the 5 MB limit."]}
    reader = csv.DictReader(io.StringIO(content.lstrip("\ufeff")))
    headers = set(reader.fieldnames or [])
    missing = sorted(CSV_REQUIRED_HEADERS - headers)
    if missing:
        return {
            "rows": [],
            "file_errors": [f"Missing required CSV columns: {', '.join(missing)}."],
        }

    existing_players = session.scalars(select(Player)).all()
    existing_names = {
        _normalized_name(player.first_name, player.last_name): player.id
        for player in existing_players
        if not player.is_anonymized
    }
    seen_names: set[str] = set()
    rows: list[dict[str, object]] = []
    for row_number, raw in enumerate(reader, start=2):
        if len(rows) >= CSV_MAX_ROWS:
            return {
                "rows": rows,
                "file_errors": [f"CSV file exceeds the {CSV_MAX_ROWS} row limit."],
            }
        source = {header: (raw.get(header) or "").strip() for header in CSV_HEADERS}
        errors: list[str] = []
        birth_year: int | None = None
        if source["birth_year"]:
            try:
                birth_year = int(source["birth_year"])
            except ValueError:
                errors.append("Birth year must be a whole number.")
        normalized: dict[str, object] = {
            **source,
            "birth_year": birth_year,
        }
        try:
            player_data = PlayerCreate.model_validate(normalized)
            normalized = player_data.model_dump()
            if session.get(SkillLevel, player_data.skill_level) is None:
                errors.append(f"Unknown skill level '{player_data.skill_level}'.")
        except ValidationError as error:
            errors.extend(_validation_messages(error))

        duplicate_id: int | None = None
        first_name = str(normalized.get("first_name") or "")
        last_name = str(normalized.get("last_name") or "")
        if first_name and last_name:
            name_key = _normalized_name(first_name, last_name)
            duplicate_id = existing_names.get(name_key)
            if duplicate_id is not None:
                errors.append("A player with this name already exists.")
            elif name_key in seen_names:
                errors.append("This name is duplicated elsewhere in the CSV.")
            seen_names.add(name_key)
        rows.append(
            {
                "row_number": row_number,
                **{field: normalized.get(field) for field in CSV_HEADERS},
                "errors": errors,
                "duplicate_player_id": duplicate_id,
            }
        )
    return {"rows": rows, "file_errors": []}


def commit_player_import(
    session: Session,
    rows: Sequence[PlayerFields],
) -> list[Player]:
    players = session.scalars(select(Player)).all()
    names = {
        _normalized_name(player.first_name, player.last_name)
        for player in players
        if not player.is_anonymized
    }
    incoming_names: set[str] = set()
    for row in rows:
        _require_skill_level(session, row.skill_level)
        key = _normalized_name(row.first_name, row.last_name)
        if key in names or key in incoming_names:
            raise ApiError(
                409,
                "duplicate_player",
                f"A player named {row.first_name} {row.last_name} already exists.",
            )
        incoming_names.add(key)

    now = utc_now()
    created = [
        Player(
            **row.model_dump(),
            is_anonymized=False,
            anonymized_at=None,
            created_at=now,
            updated_at=now,
        )
        for row in rows
    ]
    session.add_all(created)
    session.flush()
    record_audit(
        session,
        action="players_imported",
        entity_type="player",
        entity_id=None,
        after={"created_count": len(created), "player_ids": [p.id for p in created]},
    )
    session.commit()
    for player in created:
        session.refresh(player)
    return created


def _require_skill_level(session: Session, key: str) -> None:
    if session.get(SkillLevel, key) is None:
        raise ApiError(
            422,
            "unknown_skill_level",
            f"Skill level '{key}' is not configured.",
        )


def _normalized_name(first_name: str, last_name: str) -> str:
    return " ".join(f"{first_name} {last_name}".casefold().split())


def _validation_messages(error: ValidationError) -> list[str]:
    return [
        " ".join(str(part) for part in item["loc"]) + ": " + item["msg"]
        for item in error.errors()
    ]
