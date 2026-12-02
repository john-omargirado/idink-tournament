from datetime import date, time

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.api.errors import ApiError
from backend.app.models.court import Court
from backend.app.models.division import Division
from backend.app.models.division_round_rule import DivisionRoundRule
from backend.app.models.entry import Entry
from backend.app.models.setting import Setting
from backend.app.models.skill_level import SkillLevel
from backend.app.models.tournament import Tournament
from backend.app.schemas.tournament import DivisionFields, TournamentCreate
from backend.app.services.audit_service import record_audit, utc_now
from backend.app.services.settings_service import DEFAULT_SETTINGS

DEFAULT_COURTS = ("Court 1", "Court 2", "Court 3")
TOURNAMENT_EDITABLE_STATUSES = {"draft", "registration"}


def list_tournaments(session: Session) -> list[Tournament]:
    return list(
        session.scalars(
            select(Tournament).order_by(Tournament.is_active.desc(), Tournament.id.desc())
        ).all()
    )


def get_tournament(session: Session, tournament_id: int) -> Tournament:
    tournament = session.get(Tournament, tournament_id)
    if tournament is None:
        raise ApiError(404, "tournament_not_found", "Tournament was not found.")
    return tournament


def create_tournament(session: Session, data: TournamentCreate) -> Tournament:
    now = utc_now()
    settings = {
        row.key: row.value
        for row in session.scalars(select(Setting)).all()
    }
    tournament = Tournament(
        name=data.name,
        start_date=_date_string(data.start_date),
        end_date=_date_string(data.end_date),
        status="draft",
        is_active=False,
        rest_minutes=int(
            data.rest_minutes
            if data.rest_minutes is not None
            else settings.get(
                "default_rest_minutes", DEFAULT_SETTINGS["default_rest_minutes"]
            )
        ),
        match_minutes=int(
            data.match_minutes
            if data.match_minutes is not None
            else settings.get(
                "default_match_minutes", DEFAULT_SETTINGS["default_match_minutes"]
            )
        ),
        changeover_minutes=int(
            data.changeover_minutes
            if data.changeover_minutes is not None
            else settings.get(
                "default_changeover_minutes",
                DEFAULT_SETTINGS["default_changeover_minutes"],
            )
        ),
        closing_time=_time_string(data.closing_time),
        created_at=now,
        updated_at=now,
    )
    session.add(tournament)
    session.flush()
    for sort_order, court_name in enumerate(DEFAULT_COURTS, start=1):
        session.add(
            Court(
                tournament_id=tournament.id,
                name=court_name,
                sort_order=sort_order,
                is_available=True,
            )
        )
    record_audit(
        session,
        action="tournament_created",
        entity_type="tournament",
        entity_id=tournament.id,
        after=_tournament_snapshot(tournament),
        tournament_id=tournament.id,
    )
    session.commit()
    session.refresh(tournament)
    return tournament


def update_tournament(
    session: Session,
    tournament_id: int,
    updates: dict[str, object],
) -> Tournament:
    tournament = get_tournament(session, tournament_id)
    if tournament.status not in TOURNAMENT_EDITABLE_STATUSES:
        raise ApiError(
            409,
            "tournament_not_editable",
            "Tournament settings can only be changed during setup or registration.",
        )
    if any(
        field in updates and updates[field] is None
        for field in (
            "name",
            "rest_minutes",
            "match_minutes",
            "changeover_minutes",
        )
    ):
        raise ApiError(
            422,
            "invalid_tournament",
            "Tournament name and timing settings cannot be null.",
        )
    before = _tournament_snapshot(tournament)
    for field, value in updates.items():
        if field in {"start_date", "end_date"}:
            value = _date_string(value if isinstance(value, date) else None)
        elif field == "closing_time":
            value = _time_string(value if isinstance(value, time) else None)
        elif field == "name" and isinstance(value, str):
            value = value.strip()
            if not value:
                raise ApiError(422, "invalid_name", "Tournament name cannot be blank.")
        setattr(tournament, field, value)
    if tournament.start_date and tournament.end_date:
        if tournament.end_date < tournament.start_date:
            raise ApiError(422, "invalid_dates", "End date must be on or after start date.")
    tournament.updated_at = utc_now()
    session.flush()
    record_audit(
        session,
        action="tournament_updated",
        entity_type="tournament",
        entity_id=tournament.id,
        before=before,
        after=_tournament_snapshot(tournament),
        tournament_id=tournament.id,
    )
    session.commit()
    session.refresh(tournament)
    return tournament


def activate_tournament(session: Session, tournament_id: int) -> Tournament:
    tournament = get_tournament(session, tournament_id)
    if tournament.status not in TOURNAMENT_EDITABLE_STATUSES:
        raise ApiError(
            409,
            "tournament_not_activatable",
            "Only a draft or registration tournament can be activated.",
        )
    other = session.scalar(
        select(Tournament).where(
            Tournament.is_active.is_(True),
            Tournament.id != tournament.id,
        )
    )
    if other is not None:
        raise ApiError(
            409,
            "active_tournament_exists",
            f"Tournament '{other.name}' is already active.",
            {"active_tournament_id": other.id},
        )
    before = {"is_active": tournament.is_active, "status": tournament.status}
    tournament.is_active = True
    tournament.status = "registration"
    tournament.updated_at = utc_now()
    record_audit(
        session,
        action="tournament_activated",
        entity_type="tournament",
        entity_id=tournament.id,
        before=before,
        after={"is_active": True, "status": tournament.status},
        tournament_id=tournament.id,
    )
    session.commit()
    session.refresh(tournament)
    return tournament


def duplicate_tournament(session: Session, tournament_id: int) -> Tournament:
    source = get_tournament(session, tournament_id)
    now = utc_now()
    duplicate = Tournament(
        name=f"{source.name} (Copy)",
        start_date=source.start_date,
        end_date=source.end_date,
        status="draft",
        is_active=False,
        rest_minutes=source.rest_minutes,
        match_minutes=source.match_minutes,
        changeover_minutes=source.changeover_minutes,
        closing_time=source.closing_time,
        created_at=now,
        updated_at=now,
    )
    session.add(duplicate)
    session.flush()
    for court in session.scalars(
        select(Court).where(Court.tournament_id == source.id).order_by(Court.sort_order)
    ):
        session.add(
            Court(
                tournament_id=duplicate.id,
                name=court.name,
                sort_order=court.sort_order,
                is_available=court.is_available,
            )
        )
    for division in session.scalars(
        select(Division).where(Division.tournament_id == source.id).order_by(Division.id)
    ):
        new_division = Division(
            tournament_id=duplicate.id,
            name=division.name,
            gender_group=division.gender_group,
            skill_level=division.skill_level,
            age_min=division.age_min,
            age_max=division.age_max,
            format=division.format,
            status="setup",
            priority=division.priority,
            advance_per_pool=division.advance_per_pool,
            third_place_match=division.third_place_match,
            points_to_win=division.points_to_win,
            win_by=division.win_by,
            best_of=division.best_of,
            diff_cap=division.diff_cap,
            forfeit_score_winner=division.forfeit_score_winner,
            forfeit_score_loser=division.forfeit_score_loser,
            created_at=now,
            updated_at=now,
        )
        session.add(new_division)
        session.flush()
        for rule in session.scalars(
            select(DivisionRoundRule).where(
                DivisionRoundRule.division_id == division.id
            )
        ):
            session.add(
                DivisionRoundRule(
                    division_id=new_division.id,
                    stage=rule.stage,
                    round_number=rule.round_number,
                    is_final=rule.is_final,
                    points_to_win=rule.points_to_win,
                    win_by=rule.win_by,
                    best_of=rule.best_of,
                )
            )
    record_audit(
        session,
        action="tournament_duplicated",
        entity_type="tournament",
        entity_id=duplicate.id,
        after={"source_tournament_id": source.id, "name": duplicate.name},
        tournament_id=duplicate.id,
    )
    session.commit()
    session.refresh(duplicate)
    return duplicate


def list_courts(session: Session, tournament_id: int) -> list[Court]:
    get_tournament(session, tournament_id)
    return list(
        session.scalars(
            select(Court)
            .where(Court.tournament_id == tournament_id)
            .order_by(Court.sort_order)
        ).all()
    )


def update_court_availability(
    session: Session,
    court_id: int,
    *,
    is_available: bool,
) -> Court:
    court = session.get(Court, court_id)
    if court is None:
        raise ApiError(404, "court_not_found", "Court was not found.")
    if court.is_available == is_available:
        return court
    before = {"is_available": court.is_available}
    court.is_available = is_available
    record_audit(
        session,
        action="court_availability_changed",
        entity_type="court",
        entity_id=court.id,
        before=before,
        after={"is_available": court.is_available},
        tournament_id=court.tournament_id,
    )
    session.commit()
    session.refresh(court)
    return court


def replace_courts(
    session: Session,
    tournament_id: int,
    court_names: list[tuple[str, bool]],
) -> list[Court]:
    tournament = get_tournament(session, tournament_id)
    require_setup_tournament(tournament)
    normalized_names = [name.strip() for name, _ in court_names]
    if len(set(name.casefold() for name in normalized_names)) != len(normalized_names):
        raise ApiError(422, "duplicate_court", "Court names must be unique.")
    existing = list(
        session.scalars(
            select(Court)
            .where(Court.tournament_id == tournament.id)
            .order_by(Court.sort_order)
        )
    )
    before = [
        {"name": court.name, "is_available": court.is_available} for court in existing
    ]
    for court in existing:
        session.delete(court)
    session.flush()
    for order, ((name, available), normalized_name) in enumerate(
        zip(court_names, normalized_names, strict=True), start=1
    ):
        if not normalized_name:
            raise ApiError(422, "invalid_court", "Court names cannot be blank.")
        session.add(
            Court(
                tournament_id=tournament.id,
                name=normalized_name,
                sort_order=order,
                is_available=available,
            )
        )
    record_audit(
        session,
        action="courts_replaced",
        entity_type="tournament",
        entity_id=tournament.id,
        before={"courts": before},
        after={
            "courts": [
                {"name": name, "is_available": available}
                for (name, available) in zip(
                    normalized_names,
                    [available for _name, available in court_names],
                    strict=True,
                )
            ]
        },
        tournament_id=tournament.id,
    )
    session.commit()
    return list_courts(session, tournament.id)


def list_divisions(session: Session, tournament_id: int) -> list[Division]:
    get_tournament(session, tournament_id)
    return list(
        session.scalars(
            select(Division)
            .where(Division.tournament_id == tournament_id)
            .order_by(Division.priority, Division.id)
        ).all()
    )


def create_division(
    session: Session,
    tournament_id: int,
    data: DivisionFields,
) -> Division:
    tournament = get_tournament(session, tournament_id)
    require_setup_tournament(tournament)
    _require_skill_level(session, data.skill_level)
    if session.scalar(
        select(Division.id).where(
            Division.tournament_id == tournament.id,
            func.lower(Division.name) == data.name.casefold(),
        )
    ):
        raise ApiError(409, "duplicate_division", "A division with that name exists.")
    now = utc_now()
    division = Division(
        **data.model_dump(),
        tournament_id=tournament.id,
        status="setup",
        created_at=now,
        updated_at=now,
    )
    session.add(division)
    session.flush()
    record_audit(
        session,
        action="division_created",
        entity_type="division",
        entity_id=division.id,
        after=_division_snapshot(division),
        tournament_id=tournament.id,
    )
    session.commit()
    session.refresh(division)
    return division


def update_division(
    session: Session,
    division_id: int,
    updates: dict[str, object],
) -> Division:
    division = get_division(session, division_id)
    tournament = get_tournament(session, division.tournament_id)
    require_setup_tournament(tournament)
    if division.status != "setup":
        raise ApiError(409, "division_not_editable", "This division is already locked.")
    if "skill_level" in updates:
        _require_skill_level(session, str(updates["skill_level"]))
    before = _division_snapshot(division)
    for field, value in updates.items():
        if field in {
            "name",
            "gender_group",
            "skill_level",
            "format",
            "priority",
            "advance_per_pool",
            "third_place_match",
            "points_to_win",
            "win_by",
            "best_of",
            "forfeit_score_winner",
            "forfeit_score_loser",
        } and value is None:
            raise ApiError(422, "invalid_division", f"{field} cannot be null.")
        if field == "name" and isinstance(value, str):
            value = value.strip()
            if not value:
                raise ApiError(422, "invalid_division", "Division name cannot be blank.")
        setattr(division, field, value)
    if (
        division.age_min
        and division.age_max
        and division.age_max < division.age_min
    ):
        raise ApiError(
            422,
            "invalid_age_range",
            "Maximum age must be on or above minimum age.",
        )
    duplicate = session.scalar(
        select(Division.id).where(
            Division.tournament_id == division.tournament_id,
            func.lower(Division.name) == division.name.casefold(),
            Division.id != division.id,
        )
    )
    if duplicate is not None:
        raise ApiError(409, "duplicate_division", "A division with that name exists.")
    division.updated_at = utc_now()
    session.flush()
    record_audit(
        session,
        action="division_updated",
        entity_type="division",
        entity_id=division.id,
        before=before,
        after=_division_snapshot(division),
        tournament_id=tournament.id,
    )
    session.commit()
    session.refresh(division)
    return division


def delete_division(session: Session, division_id: int) -> None:
    division = get_division(session, division_id)
    tournament = get_tournament(session, division.tournament_id)
    require_setup_tournament(tournament)
    if session.scalar(
        select(func.count()).select_from(Entry).where(Entry.division_id == division.id)
    ):
        raise ApiError(
            409,
            "division_has_entries",
            "Remove the division's entries before deleting it.",
        )
    before = _division_snapshot(division)
    record_audit(
        session,
        action="division_deleted",
        entity_type="division",
        entity_id=division.id,
        before=before,
        after=None,
        tournament_id=tournament.id,
    )
    session.delete(division)
    session.commit()


def suggest_format(session: Session, division_id: int) -> dict[str, object]:
    division = get_division(session, division_id)
    entry_count = int(
        session.scalar(
            select(func.count()).select_from(Entry).where(
                Entry.division_id == division.id,
                Entry.status == "active",
            )
        )
        or 0
    )
    if entry_count < 2:
        return {
            "entry_count": entry_count,
            "can_run": False,
            "format": None,
            "message": "At least two pairs are required.",
        }
    if entry_count <= 5:
        return {
            "entry_count": entry_count,
            "can_run": True,
            "format": "round_robin",
            "message": "One round robin is recommended.",
        }
    return {
        "entry_count": entry_count,
        "can_run": True,
        "format": "pools_knockout",
        "message": "Pool play into single elimination is recommended.",
    }


def get_division(session: Session, division_id: int) -> Division:
    division = session.get(Division, division_id)
    if division is None:
        raise ApiError(404, "division_not_found", "Division was not found.")
    return division


def require_setup_tournament(tournament: Tournament) -> None:
    if tournament.status not in TOURNAMENT_EDITABLE_STATUSES:
        raise ApiError(
            409,
            "tournament_not_editable",
            "Tournament setup can only be changed during draft or registration.",
        )


def list_round_rules(session: Session, division_id: int) -> list[DivisionRoundRule]:
    division = get_division(session, division_id)
    return list(
        session.scalars(
            select(DivisionRoundRule)
            .where(DivisionRoundRule.division_id == division.id)
            .order_by(DivisionRoundRule.stage, DivisionRoundRule.round_number)
        ).all()
    )


def replace_round_rules(
    session: Session,
    division_id: int,
    rules: list[dict[str, object]],
) -> list[DivisionRoundRule]:
    division = get_division(session, division_id)
    tournament = get_tournament(session, division.tournament_id)
    require_setup_tournament(tournament)
    if division.status != "setup":
        raise ApiError(409, "division_not_editable", "This division is already locked.")
    current = list(
        session.scalars(
            select(DivisionRoundRule).where(
                DivisionRoundRule.division_id == division.id
            )
        ).all()
    )
    before = [
        {
            "stage": row.stage,
            "round_number": row.round_number,
            "is_final": row.is_final,
            "points_to_win": row.points_to_win,
            "win_by": row.win_by,
            "best_of": row.best_of,
        }
        for row in current
    ]
    for row in current:
        session.delete(row)
    for values in rules:
        session.add(DivisionRoundRule(division_id=division.id, **values))
    record_audit(
        session,
        action="division_round_rules_updated",
        entity_type="division",
        entity_id=division.id,
        before={"rules": before},
        after={"rules": rules},
        tournament_id=tournament.id,
    )
    session.commit()
    return list(
        session.scalars(
            select(DivisionRoundRule).where(
                DivisionRoundRule.division_id == division.id
            )
        ).all()
    )


def _require_skill_level(session: Session, key: str) -> None:
    if session.get(SkillLevel, key) is None:
        raise ApiError(422, "unknown_skill_level", f"Skill level '{key}' is not configured.")


def _date_string(value: date | None) -> str | None:
    return value.isoformat() if value is not None else None


def _time_string(value: time | None) -> str | None:
    return value.isoformat(timespec="minutes") if value is not None else None


def _tournament_snapshot(tournament: Tournament) -> dict[str, object]:
    return {
        "name": tournament.name,
        "start_date": tournament.start_date,
        "end_date": tournament.end_date,
        "status": tournament.status,
        "is_active": tournament.is_active,
        "rest_minutes": tournament.rest_minutes,
        "match_minutes": tournament.match_minutes,
        "changeover_minutes": tournament.changeover_minutes,
        "closing_time": tournament.closing_time,
    }


def _division_snapshot(division: Division) -> dict[str, object]:
    return {
        "tournament_id": division.tournament_id,
        "name": division.name,
        "gender_group": division.gender_group,
        "skill_level": division.skill_level,
        "age_min": division.age_min,
        "age_max": division.age_max,
        "format": division.format,
        "status": division.status,
        "priority": division.priority,
        "advance_per_pool": division.advance_per_pool,
        "third_place_match": division.third_place_match,
        "points_to_win": division.points_to_win,
        "win_by": division.win_by,
        "best_of": division.best_of,
        "diff_cap": division.diff_cap,
        "forfeit_score_winner": division.forfeit_score_winner,
        "forfeit_score_loser": division.forfeit_score_loser,
    }
