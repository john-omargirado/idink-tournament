from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.app.api.errors import ApiError
from backend.app.engine import (
    BracketMatch,
    Entry as EngineEntry,
    GameScore,
    MatchResult,
    PoolStanding,
    RoundRule,
    ScoringRule,
    Standing,
    calculate_standings,
    forfeit_match as engine_forfeit,
    generate_bracket,
    recompute_bracket,
    resolve_scoring_rule,
    retire_match as engine_retire,
    seed_across_pools,
    validate_match_score,
    withdraw_remaining_matches,
)
from backend.app.models.division import Division
from backend.app.models.division_round_rule import DivisionRoundRule
from backend.app.models.draw_draft import DrawDraft
from backend.app.models.entry import Entry
from backend.app.models.game import Game
from backend.app.models.match import Match
from backend.app.models.pool import Pool
from backend.app.models.pool_entry import PoolEntry
from backend.app.models.tournament import Tournament
from backend.app.schemas.matches import (
    EditPreviewResponse,
    GameScoreInput,
    MatchGameResponse,
    MatchResponse,
    PoolEntryResponse,
    PoolResponse,
    StandingResponse,
)
from backend.app.services.audit_service import record_audit, utc_now
from backend.app.services.tournament_service import get_division, get_tournament


def list_pools(session: Session, division_id: int) -> list[PoolResponse]:
    division = get_division(session, division_id)
    if division.status == "setup":
        return []
    pools = list(
        session.scalars(
            select(Pool)
            .where(Pool.division_id == division_id)
            .order_by(Pool.sort_order)
        ).all()
    )
    pool_ids = [pool.id for pool in pools]
    entries_by_pool: dict[int, list[PoolEntryResponse]] = {
        pool_id: [] for pool_id in pool_ids
    }
    if pool_ids:
        rows = session.execute(
            select(PoolEntry.pool_id, Entry.id, Entry.display_name)
            .join(Entry, Entry.id == PoolEntry.entry_id)
            .where(PoolEntry.pool_id.in_(pool_ids))
            .order_by(PoolEntry.pool_id, Entry.id)
        ).all()
        for pool_id, entry_id, display_name in rows:
            entries_by_pool[pool_id].append(
                PoolEntryResponse(id=entry_id, display_name=display_name)
            )
    return [
        PoolResponse(
            id=pool.id,
            division_id=pool.division_id,
            name=pool.name,
            sort_order=pool.sort_order,
            entries=entries_by_pool[pool.id],
        )
        for pool in pools
    ]


def list_matches(
    session: Session,
    division_id: int,
    *,
    stage: str | None = None,
    status: str | None = None,
) -> list[MatchResponse]:
    division = get_division(session, division_id)
    if division.status == "setup":
        return []
    statement = select(Match).where(Match.division_id == division_id)
    if stage is not None:
        statement = statement.where(Match.stage == stage)
    if status is not None:
        statement = statement.where(Match.status == status)
    matches = list(
        session.scalars(
            statement.order_by(
                Match.stage,
                Match.round_number,
                Match.position,
                Match.id,
            )
        ).all()
    )
    return _match_responses(session, matches)


def get_match(session: Session, match_id: int) -> MatchResponse:
    match = session.get(Match, match_id)
    if match is None:
        raise ApiError(404, "match_not_found", "Match was not found.")
    return _match_responses(session, [match])[0]


def get_standings(
    session: Session,
    division_id: int,
) -> list[StandingResponse]:
    division = get_division(session, division_id)
    if division.status == "setup":
        return []
    pools = list(
        session.scalars(
            select(Pool)
            .where(Pool.division_id == division_id)
            .order_by(Pool.sort_order)
        ).all()
    )
    if not pools:
        entries = list(
            session.scalars(
                select(Entry)
                .where(Entry.division_id == division_id)
                .order_by(Entry.id)
            ).all()
        )
        matches = list(
            session.scalars(
                select(Match)
                .where(
                    Match.division_id == division_id,
                    Match.stage == "pool",
                    Match.pool_id.is_(None),
                )
                .order_by(Match.position)
            ).all()
        )
        standings = calculate_standings(
            _engine_entries(entries),
            _engine_results(session, matches),
            division.diff_cap,
        )
        return [
            _standing_response(session, row, position, None)
            for position, row in enumerate(standings, start=1)
        ]

    responses: list[StandingResponse] = []
    for pool in pools:
        entries = list(
            session.scalars(
                select(Entry)
                .join(PoolEntry, PoolEntry.entry_id == Entry.id)
                .where(PoolEntry.pool_id == pool.id)
                .order_by(Entry.id)
            ).all()
        )
        matches = list(
            session.scalars(
                select(Match)
                .where(Match.division_id == division_id, Match.pool_id == pool.id)
                .order_by(Match.position)
            ).all()
        )
        standings = calculate_standings(
            _engine_entries(entries),
            _engine_results(session, matches),
            division.diff_cap,
        )
        responses.extend(
            _standing_response(session, row, position, pool)
            for position, row in enumerate(standings, start=1)
        )
    return responses


def get_bracket(session: Session, division_id: int) -> list[MatchResponse]:
    division = get_division(session, division_id)
    if division.status == "setup":
        return []
    matches = list(
        session.scalars(
            select(Match)
            .where(
                Match.division_id == division_id,
                Match.stage.in_(("knockout", "third_place")),
            )
            .order_by(Match.round_number, Match.position, Match.id)
        ).all()
    )
    return _match_responses(session, matches)


def preview_score_edit(
    session: Session,
    match_id: int,
    games: list[GameScoreInput],
) -> EditPreviewResponse:
    match, division = _get_match_and_division(session, match_id)
    if match.status not in {"completed", "forfeited"}:
        raise ApiError(409, "match_not_scored", "Only a scored match can be edited.")
    winner_entry_id, loser_entry_id, _result_games = _validate_score(
        session,
        match,
        division,
        games,
    )
    affected = _affected_matches(
        session,
        match,
        winner_entry_id,
        loser_entry_id,
    )
    return EditPreviewResponse(
        match_id=match.id,
        affected_matches=_match_responses(session, affected),
    )


def enter_score(
    session: Session,
    match_id: int,
    games: list[GameScoreInput],
) -> MatchResponse:
    match, division = _get_match_and_division(session, match_id)
    if match.status not in {"ready", "in_progress"} or match.is_bye:
        raise ApiError(409, "match_not_ready", "This match is not ready for scoring.")
    winner_entry_id, loser_entry_id, result_games = _validate_score(
        session,
        match,
        division,
        games,
    )
    before = _match_snapshot(session, match)
    _save_result(
        session,
        match,
        result_games,
        status="completed",
        winner_entry_id=winner_entry_id,
        forfeit_by_entry_id=None,
    )
    now = utc_now()
    if match.stage in {"knockout", "third_place"}:
        _recompute_bracket(session, division.id, match.id, winner_entry_id, loser_entry_id)
        _advance_withdrawn_entries(session, division)
    _mark_progress(session, division, match, now)
    session.flush()
    record_audit(
        session,
        action="score_entered",
        entity_type="match",
        entity_id=match.id,
        before=before,
        after=_match_snapshot(session, match),
        tournament_id=division.tournament_id,
    )
    session.commit()
    return get_match(session, match.id)


def edit_score(
    session: Session,
    match_id: int,
    games: list[GameScoreInput],
    *,
    confirm_recompute: bool,
) -> tuple[MatchResponse, tuple[int, ...]]:
    match, division = _get_match_and_division(session, match_id)
    if match.status not in {"completed", "forfeited"}:
        raise ApiError(409, "match_not_scored", "Only a scored match can be edited.")
    winner_entry_id, loser_entry_id, result_games = _validate_score(
        session,
        match,
        division,
        games,
    )
    affected = _affected_matches(
        session,
        match,
        winner_entry_id,
        loser_entry_id,
    )
    affected_ids = tuple(row.id for row in affected)
    if affected_ids and not confirm_recompute:
        raise ApiError(
            409,
            "confirmation_required",
            "Confirm before recomputing dependent matches.",
            {"affected_match_ids": list(affected_ids)},
        )

    before = _match_snapshot(session, match)
    _save_result(
        session,
        match,
        result_games,
        status="completed",
        winner_entry_id=winner_entry_id,
        forfeit_by_entry_id=None,
    )
    if match.stage in {"knockout", "third_place"}:
        _recompute_bracket(session, division.id, match.id, winner_entry_id, loser_entry_id)
        _advance_withdrawn_entries(session, division)
    elif any(row.stage in {"knockout", "third_place"} for row in affected):
        session.execute(
            delete(Match).where(
                Match.division_id == division.id,
                Match.stage.in_(("knockout", "third_place")),
            )
        )
        division.status = "pool_play"
        _generate_knockout_rows(session, division)
    _mark_progress(session, division, match, utc_now())
    session.flush()
    record_audit(
        session,
        action="score_edited",
        entity_type="match",
        entity_id=match.id,
        before=before,
        after={
            **_match_snapshot(session, match),
            "affected_match_ids": list(affected_ids),
        },
        tournament_id=division.tournament_id,
    )
    session.commit()
    return get_match(session, match.id), affected_ids


def record_forfeit(
    session: Session,
    match_id: int,
    forfeit_by_entry_id: int,
) -> MatchResponse:
    match, division = _get_match_and_division(session, match_id)
    if match.status != "ready" or match.is_bye:
        raise ApiError(
            409,
            "match_not_ready",
            "A forfeit can only be recorded on a ready match.",
        )
    if match.entry_a_id is None or match.entry_b_id is None:
        raise ApiError(409, "match_entries_missing", "Both pairs must be known.")
    if forfeit_by_entry_id not in {match.entry_a_id, match.entry_b_id}:
        raise ApiError(
            422,
            "invalid_forfeiter",
            "The forfeiting pair must be one of the match entries.",
        )
    result = engine_forfeit(
        match.id,
        match.entry_a_id,
        match.entry_b_id,
        forfeit_by_entry_id,
        division.forfeit_score_winner,
        division.forfeit_score_loser,
    )
    before = _match_snapshot(session, match)
    _save_result(
        session,
        match,
        result.games,
        status="forfeited",
        winner_entry_id=result.winner_entry_id,
        forfeit_by_entry_id=forfeit_by_entry_id,
    )
    if match.stage in {"knockout", "third_place"}:
        _recompute_bracket(
            session,
            division.id,
            match.id,
            result.winner_entry_id,
            result.loser_entry_id,
        )
        _advance_withdrawn_entries(session, division)
    _mark_progress(session, division, match, utc_now())
    session.flush()
    record_audit(
        session,
        action="forfeit",
        entity_type="match",
        entity_id=match.id,
        before=before,
        after=_match_snapshot(session, match),
        tournament_id=division.tournament_id,
    )
    session.commit()
    return get_match(session, match.id)


def retire_match(
    session: Session,
    match_id: int,
    retiring_entry_id: int,
    games: list[GameScoreInput],
) -> MatchResponse:
    match, division = _get_match_and_division(session, match_id)
    if match.status not in {"ready", "in_progress"} or match.is_bye:
        raise ApiError(409, "match_not_active", "Only an active match can be retired.")
    if match.entry_a_id is None or match.entry_b_id is None:
        raise ApiError(409, "match_entries_missing", "Both pairs must be known.")
    if retiring_entry_id not in {match.entry_a_id, match.entry_b_id}:
        raise ApiError(
            422,
            "invalid_retiring_entry",
            "The retiring pair must be one of the match entries.",
        )
    rule = _scoring_rule(session, match, division)
    completed_games = _partial_game_scores(games, rule)
    result = engine_retire(
        match.id,
        match.entry_a_id,
        match.entry_b_id,
        retiring_entry_id,
        division.forfeit_score_winner,
        division.forfeit_score_loser,
        completed_games,
    )
    before = _match_snapshot(session, match)
    _save_result(
        session,
        match,
        result.games,
        status="forfeited",
        winner_entry_id=result.winner_entry_id,
        forfeit_by_entry_id=retiring_entry_id,
    )
    if match.stage in {"knockout", "third_place"}:
        _recompute_bracket(
            session,
            division.id,
            match.id,
            result.winner_entry_id,
            result.loser_entry_id,
        )
        _advance_withdrawn_entries(session, division)
    _mark_progress(session, division, match, utc_now())
    session.flush()
    record_audit(
        session,
        action="retirement",
        entity_type="match",
        entity_id=match.id,
        before=before,
        after=_match_snapshot(session, match),
        tournament_id=division.tournament_id,
    )
    session.commit()
    return get_match(session, match.id)


def withdraw_entry(session: Session, entry_id: int) -> tuple[int, ...]:
    entry = session.get(Entry, entry_id)
    if entry is None:
        raise ApiError(404, "entry_not_found", "Pair entry was not found.")
    division = get_division(session, entry.division_id)
    if division.status not in {"locked", "pool_play", "knockout"}:
        raise ApiError(409, "entry_not_started", "Only a locked division entry can withdraw.")
    if entry.status != "active":
        raise ApiError(409, "entry_not_active", "This pair is not active.")
    before = {"status": entry.status, "withdrawn_at": entry.withdrawn_at}
    entry.status = "withdrawn"
    entry.withdrawn_at = utc_now()
    entry.updated_at = entry.withdrawn_at
    matches = list(
        session.scalars(
            select(Match)
            .where(Match.division_id == division.id)
            .order_by(Match.round_number, Match.position, Match.id)
        ).all()
    )
    engine_matches = [
        _engine_match_result(session, match)
        for match in matches
        if match.entry_a_id is not None
        and match.entry_b_id is not None
        and match.status in {"pending", "ready", "in_progress"}
    ]
    updated = withdraw_remaining_matches(
        entry.id,
        engine_matches,
        division.forfeit_score_winner,
        division.forfeit_score_loser,
    )
    updated_by_id = {result.match_id: result for result in updated}
    changed_ids: list[int] = []
    for match in matches:
        result = updated_by_id.get(match.id)
        if result is None or result.status != "forfeited":
            continue
        _save_result(
            session,
            match,
            result.games,
            status="forfeited",
            winner_entry_id=result.winner_entry_id,
            forfeit_by_entry_id=result.forfeit_by_entry_id,
        )
        changed_ids.append(match.id)
        if match.stage in {"knockout", "third_place"}:
            _recompute_bracket(
                session,
                division.id,
                match.id,
                result.winner_entry_id,
                result.loser_entry_id,
            )
    _advance_withdrawn_entries(session, division)
    _mark_progress(session, division, None, utc_now())
    session.flush()
    record_audit(
        session,
        action="withdrawal",
        entity_type="entry",
        entity_id=entry.id,
        before=before,
        after={"status": entry.status, "withdrawn_at": entry.withdrawn_at},
        tournament_id=division.tournament_id,
    )
    session.commit()
    return tuple(changed_ids)


def generate_knockout(session: Session, division_id: int) -> tuple[int, ...]:
    division = get_division(session, division_id)
    if division.format != "pools_knockout" or division.status not in {
        "locked",
        "pool_play",
    }:
        raise ApiError(409, "knockout_not_available", "This division cannot generate a bracket.")
    if session.scalar(
        select(Match.id)
        .where(
            Match.division_id == division.id,
            Match.stage == "pool",
            Match.status.not_in(("completed", "forfeited")),
        )
        .limit(1)
    ) is not None:
        raise ApiError(
            409,
            "pool_matches_incomplete",
            "Complete every pool match before generating the knockout bracket.",
        )
    if session.scalar(
        select(Match.id)
        .where(
            Match.division_id == division.id,
            Match.stage.in_(("knockout", "third_place")),
        )
        .limit(1)
    ) is not None:
        raise ApiError(409, "bracket_exists", "The knockout bracket already exists.")
    matches = _generate_knockout_rows(session, division)
    tournament = get_tournament(session, division.tournament_id)
    record_audit(
        session,
        action="knockout_generated",
        entity_type="division",
        entity_id=division.id,
        after={"match_ids": [match.id for match in matches]},
        tournament_id=tournament.id,
    )
    session.commit()
    return tuple(match.id for match in matches)


def unlock_division(
    session: Session,
    division_id: int,
    *,
    confirm: bool,
) -> None:
    if not confirm:
        raise ApiError(409, "confirmation_required", "Confirm before unlocking the division.")
    division = get_division(session, division_id)
    if division.status != "locked":
        raise ApiError(409, "division_not_locked", "Only a locked division can be unlocked.")
    tournament = get_tournament(session, division.tournament_id)
    division_ids = select(Division.id).where(Division.tournament_id == tournament.id)
    match_ids = select(Match.id).where(Match.division_id.in_(division_ids))
    scored = session.scalar(
        select(Match.id)
        .where(
            Match.division_id.in_(division_ids),
            Match.status.in_(("in_progress", "completed", "forfeited")),
        )
        .limit(1)
    )
    has_games = session.scalar(
        select(Game.id).where(Game.match_id.in_(match_ids)).limit(1)
    )
    if scored is not None or has_games is not None:
        raise ApiError(
            409,
            "tournament_has_scores",
            "A division cannot be unlocked after any match has started or been scored.",
        )
    _discard_locked_division(session, division, tournament)
    record_audit(
        session,
        action="tournament_unlocked",
        entity_type="division",
        entity_id=division.id,
        before={"status": "locked"},
        after={"status": "setup"},
        tournament_id=tournament.id,
    )
    session.commit()


def _generate_knockout_rows(
    session: Session,
    division: Division,
) -> list[Match]:
    pools = list(
        session.scalars(
            select(Pool)
            .where(Pool.division_id == division.id)
            .order_by(Pool.sort_order)
        ).all()
    )
    if len(pools) < 2:
        raise ApiError(409, "pools_missing", "Lock pools before generating a bracket.")
    pool_standings: list[PoolStanding] = []
    for pool in pools:
        standings = _standings_for_pool(session, division, pool)
        active_standings = [
            standing
            for standing in standings
            if (
                (entry := session.get(Entry, standing.entry_id)) is not None
                and entry.status == "active"
            )
        ]
        for position, standing in enumerate(active_standings, start=1):
            entry = session.get(Entry, standing.entry_id)
            if entry is None or entry.random_tiebreak is None:
                raise ApiError(
                    409,
                    "random_tiebreak_missing",
                    "Every pair needs a stored draw value before seeding.",
                )
            games = standing.games_counted
            pool_standings.append(
                PoolStanding(
                    entry_id=standing.entry_id,
                    pool_index=pool.sort_order,
                    position=position,
                    win_percentage=standing.win_percentage,
                    average_point_differential_per_game=(
                        standing.point_differential / games if games else 0.0
                    ),
                    average_points_per_game=(
                        standing.points_scored / games if games else 0.0
                    ),
                    random_tiebreak=entry.random_tiebreak,
                )
            )
    seed_order = seed_across_pools(
        [
            standing
            for standing in pool_standings
            if standing.position <= division.advance_per_pool
        ]
    )
    if len(seed_order) < 2:
        raise ApiError(409, "not_enough_advancers", "At least two pairs must advance.")
    bracket = generate_bracket(seed_order, division.third_place_match)
    now = utc_now()
    database_ids: dict[int, int] = {}
    rows_by_engine_id: dict[int, BracketMatch] = {
        match.id: match for match in bracket
    }
    created: list[Match] = []
    for engine_match in bracket:
        match = Match(
            division_id=division.id,
            stage=engine_match.stage,
            pool_id=None,
            round_number=engine_match.round_number,
            position=engine_match.position,
            entry_a_id=engine_match.entry_a_id,
            entry_b_id=engine_match.entry_b_id,
            source_a_match_id=database_ids.get(engine_match.source_a_match_id),
            source_a_kind=engine_match.source_a_kind,
            source_b_match_id=database_ids.get(engine_match.source_b_match_id),
            source_b_kind=engine_match.source_b_kind,
            is_bye=engine_match.is_bye,
            status=_initial_bracket_status(engine_match),
            ready_at=now if _initial_bracket_status(engine_match) == "ready" else None,
            completed_at=now if engine_match.is_bye else None,
            winner_entry_id=engine_match.winner_entry_id,
            created_at=now,
            updated_at=now,
        )
        session.add(match)
        session.flush()
        database_ids[engine_match.id] = match.id
        created.append(match)
    division.status = "knockout"
    division.updated_at = now
    session.flush()
    return created


def _initial_bracket_status(match: BracketMatch) -> str:
    if match.is_bye:
        return "completed"
    if match.entry_a_id is not None and match.entry_b_id is not None:
        return "ready"
    return "pending"


def _standings_for_pool(
    session: Session,
    division: Division,
    pool: Pool,
) -> tuple[Standing, ...]:
    entries = list(
        session.scalars(
            select(Entry)
            .join(PoolEntry, PoolEntry.entry_id == Entry.id)
            .where(PoolEntry.pool_id == pool.id)
            .order_by(Entry.id)
        ).all()
    )
    matches = list(
        session.scalars(
            select(Match)
            .where(Match.division_id == division.id, Match.pool_id == pool.id)
            .order_by(Match.position)
        ).all()
    )
    return calculate_standings(
        _engine_entries(entries),
        _engine_results(session, matches),
        division.diff_cap,
    )


def _engine_entries(entries: list[Entry]) -> tuple[EngineEntry, ...]:
    result: list[EngineEntry] = []
    for entry in entries:
        if entry.random_tiebreak is None:
            raise ApiError(
                409,
                "random_tiebreak_missing",
                "The division must be locked before standings can be calculated.",
            )
        result.append(EngineEntry(entry.id, entry.random_tiebreak, entry.status))
    return tuple(result)


def _engine_results(session: Session, matches: list[Match]) -> tuple[MatchResult, ...]:
    return tuple(
        _engine_match_result(session, match)
        for match in matches
        if match.status in {"completed", "forfeited"}
    )


def _engine_match_result(session: Session, match: Match) -> MatchResult:
    if match.entry_a_id is None or match.entry_b_id is None:
        raise ApiError(409, "match_entries_missing", "A completed match is missing a pair.")
    games = tuple(
        GameScore(game.score_a, game.score_b, game.is_forfeit)
        for game in session.scalars(
            select(Game).where(Game.match_id == match.id).order_by(Game.game_number)
        ).all()
    )
    return MatchResult(
        match_id=match.id,
        entry_a_id=match.entry_a_id,
        entry_b_id=match.entry_b_id,
        games=games,
        status=match.status,
        forfeit_by_entry_id=match.forfeit_by_entry_id,
    )


def _standing_response(
    session: Session,
    standing: Standing,
    position: int,
    pool: Pool | None,
) -> StandingResponse:
    entry = session.get(Entry, standing.entry_id)
    if entry is None:
        raise ApiError(409, "entry_not_found", "A standings pair no longer exists.")
    return StandingResponse(
        entry_id=standing.entry_id,
        display_name=entry.display_name,
        pool_id=pool.id if pool else None,
        pool_name=pool.name if pool else None,
        position=position,
        wins=standing.wins,
        losses=standing.losses,
        win_percentage=standing.win_percentage,
        point_differential=standing.point_differential,
        points_scored=standing.points_scored,
        games_counted=standing.games_counted,
        tiebreak_reason=standing.tiebreak_reason,
    )


def _match_responses(
    session: Session,
    matches: list[Match],
) -> list[MatchResponse]:
    entry_ids = {
        entry_id
        for match in matches
        for entry_id in (match.entry_a_id, match.entry_b_id)
        if entry_id is not None
    }
    names = {
        entry.id: entry.display_name
        for entry in session.scalars(select(Entry).where(Entry.id.in_(entry_ids))).all()
    } if entry_ids else {}
    games_by_match: dict[int, list[MatchGameResponse]] = {
        match.id: [] for match in matches
    }
    if matches:
        games = session.scalars(
            select(Game)
            .where(Game.match_id.in_([match.id for match in matches]))
            .order_by(Game.match_id, Game.game_number)
        ).all()
        for game in games:
            games_by_match[game.match_id].append(
                MatchGameResponse(
                    game_number=game.game_number,
                    a=game.score_a,
                    b=game.score_b,
                    is_forfeit=game.is_forfeit,
                )
            )
    return [
        MatchResponse(
            id=match.id,
            division_id=match.division_id,
            stage=match.stage,
            pool_id=match.pool_id,
            round_number=match.round_number,
            position=match.position,
            entry_a_id=match.entry_a_id,
            entry_a_name=names.get(match.entry_a_id),
            entry_b_id=match.entry_b_id,
            entry_b_name=names.get(match.entry_b_id),
            source_a_match_id=match.source_a_match_id,
            source_a_kind=match.source_a_kind,
            source_b_match_id=match.source_b_match_id,
            source_b_kind=match.source_b_kind,
            is_bye=match.is_bye,
            status=match.status,
            court_id=match.court_id,
            ready_at=match.ready_at,
            started_at=match.started_at,
            completed_at=match.completed_at,
            winner_entry_id=match.winner_entry_id,
            forfeit_by_entry_id=match.forfeit_by_entry_id,
            games=games_by_match[match.id],
        )
        for match in matches
    ]


def _get_match_and_division(
    session: Session,
    match_id: int,
) -> tuple[Match, Division]:
    match = session.get(Match, match_id)
    if match is None:
        raise ApiError(404, "match_not_found", "Match was not found.")
    return match, get_division(session, match.division_id)


def _validate_score(
    session: Session,
    match: Match,
    division: Division,
    games: list[GameScoreInput],
) -> tuple[int, int, tuple[GameScore, ...]]:
    if match.entry_a_id is None or match.entry_b_id is None:
        raise ApiError(409, "match_entries_missing", "Both pairs must be known.")
    result_games = tuple(GameScore(game.a, game.b) for game in games)
    try:
        winning_side = validate_match_score(
            result_games,
            _scoring_rule(session, match, division),
        )
    except ValueError as error:
        raise ApiError(422, "invalid_score", str(error)) from error
    winner = match.entry_a_id if winning_side == 0 else match.entry_b_id
    loser = match.entry_b_id if winning_side == 0 else match.entry_a_id
    return winner, loser, result_games


def _scoring_rule(
    session: Session,
    match: Match,
    division: Division,
) -> ScoringRule:
    rows = list(
        session.scalars(
            select(DivisionRoundRule).where(
                DivisionRoundRule.division_id == division.id
            )
        ).all()
    )
    round_rules = [
        RoundRule(
            stage=row.stage,
            rule=ScoringRule(row.points_to_win, row.win_by, row.best_of),
            round_number=row.round_number,
            is_final=row.is_final,
        )
        for row in rows
    ]
    is_final = False
    if match.stage == "knockout":
        max_round = session.scalar(
            select(Match.round_number)
            .where(Match.division_id == division.id, Match.stage == "knockout")
            .order_by(Match.round_number.desc())
            .limit(1)
        )
        is_final = match.round_number == max_round
    default_best_of = 3 if is_final else division.best_of
    default = ScoringRule(
        division.points_to_win,
        division.win_by,
        default_best_of,
    )
    return resolve_scoring_rule(
        match.stage,
        match.round_number,
        is_final,
        round_rules,
        default,
    )


def _partial_game_scores(
    games: list[GameScoreInput],
    rule: ScoringRule,
) -> tuple[GameScore, ...]:
    if len(games) >= rule.best_of:
        raise ApiError(
            422,
            "invalid_retirement_games",
            "A retirement must leave the match undecided.",
        )
    scores = tuple(GameScore(game.a, game.b) for game in games)
    wins = [0, 0]
    for game in scores:
        if game.score_a == game.score_b:
            raise ApiError(422, "invalid_retirement_games", "A game cannot end in a tie.")
        if max(game.score_a, game.score_b) < rule.points_to_win:
            raise ApiError(
                422,
                "invalid_retirement_games",
                "A completed game is below points-to-win.",
            )
        if abs(game.score_a - game.score_b) < rule.win_by:
            raise ApiError(
                422,
                "invalid_retirement_games",
                "A completed game does not satisfy the win-by rule.",
            )
        wins[0 if game.score_a > game.score_b else 1] += 1
    if max(wins) > rule.best_of // 2:
        raise ApiError(
            422,
            "invalid_retirement_games",
            "The completed games already decide the match.",
        )
    return scores


def _save_result(
    session: Session,
    match: Match,
    games: tuple[GameScore, ...],
    *,
    status: str,
    winner_entry_id: int | None,
    forfeit_by_entry_id: int | None,
) -> None:
    session.execute(delete(Game).where(Game.match_id == match.id))
    for game_number, game in enumerate(games, start=1):
        session.add(
            Game(
                match_id=match.id,
                game_number=game_number,
                score_a=game.score_a,
                score_b=game.score_b,
                is_forfeit=game.is_forfeit,
            )
        )
    now = utc_now()
    match.status = status
    match.winner_entry_id = winner_entry_id
    match.forfeit_by_entry_id = forfeit_by_entry_id
    match.completed_at = now
    match.updated_at = now
    session.flush()




def _bracket_matches(session: Session, division_id: int) -> list[Match]:
    return list(
        session.scalars(
            select(Match)
            .where(
                Match.division_id == division_id,
                Match.stage.in_(("knockout", "third_place")),
            )
            .order_by(Match.round_number, Match.position, Match.id)
        ).all()
    )


def _engine_bracket_match(match: Match) -> BracketMatch:
    loser = None
    if match.winner_entry_id is not None:
        if match.entry_a_id == match.winner_entry_id:
            loser = match.entry_b_id
        elif match.entry_b_id == match.winner_entry_id:
            loser = match.entry_a_id
    return BracketMatch(
        id=match.id,
        round_number=match.round_number,
        position=match.position,
        stage=match.stage,
        entry_a_id=match.entry_a_id,
        entry_b_id=match.entry_b_id,
        source_a_match_id=match.source_a_match_id,
        source_a_kind=match.source_a_kind,
        source_b_match_id=match.source_b_match_id,
        source_b_kind=match.source_b_kind,
        is_bye=match.is_bye,
        winner_entry_id=match.winner_entry_id,
        loser_entry_id=loser,
    )


def _affected_matches(
    session: Session,
    match: Match,
    winner_entry_id: int,
    loser_entry_id: int,
) -> list[Match]:
    if match.stage == "pool":
        bracket = _bracket_matches(session, match.division_id)
        return bracket
    bracket_rows = _bracket_matches(session, match.division_id)
    if not bracket_rows:
        return []
    engine_matches = [_engine_bracket_match(row) for row in bracket_rows]
    recomputed = recompute_bracket(
        engine_matches,
        match.id,
        winner_entry_id,
        loser_entry_id,
    )
    affected_ids = set(recomputed.affected_match_ids)
    return [row for row in bracket_rows if row.id in affected_ids]


def _recompute_bracket(
    session: Session,
    division_id: int,
    changed_match_id: int,
    winner_entry_id: int | None,
    loser_entry_id: int | None,
) -> tuple[int, ...]:
    rows = _bracket_matches(session, division_id)
    if not rows:
        return ()
    recomputed = recompute_bracket(
        [_engine_bracket_match(row) for row in rows],
        changed_match_id,
        winner_entry_id,
        loser_entry_id,
    )
    changed_rows = {row.id: row for row in rows}
    updates = {item.id: item for item in recomputed.matches}
    affected_ids = set(recomputed.affected_match_ids)
    now = utc_now()
    for match_id in affected_ids:
        row = changed_rows[match_id]
        item = updates[match_id]
        old_status = row.status
        row.entry_a_id = item.entry_a_id
        row.entry_b_id = item.entry_b_id
        row.winner_entry_id = item.winner_entry_id
        row.forfeit_by_entry_id = None
        row.completed_at = None
        row.started_at = None
        row.court_id = None
        if item.is_bye:
            row.status = "completed"
            row.completed_at = now
        elif item.entry_a_id is not None and item.entry_b_id is not None:
            row.status = "ready"
            row.ready_at = row.ready_at if old_status == "ready" else now
        else:
            row.status = "pending"
            row.ready_at = None
        row.updated_at = now
        session.execute(delete(Game).where(Game.match_id == row.id))
    session.flush()
    division = get_division(session, division_id)
    if division.status == "knockout" and all(
        row.status in {"completed", "forfeited"}
        for row in session.scalars(
            select(Match)
            .where(
                Match.division_id == division_id,
                Match.stage.in_(("knockout", "third_place")),
            )
        ).all()
    ):
        division.status = "completed"
        division.updated_at = now
    return recomputed.affected_match_ids


def _mark_progress(
    session: Session,
    division: Division,
    changed_match: Match | None,
    now: str,
) -> None:
    tournament = get_tournament(session, division.tournament_id)
    if tournament.status != "in_progress":
        tournament.status = "in_progress"
        tournament.updated_at = now
    if division.status == "locked" and changed_match is None:
        division.status = "pool_play"
        division.updated_at = now
    if changed_match is not None and changed_match.stage == "pool":
        if division.status == "locked":
            division.status = "pool_play"
            division.updated_at = now
    if division.format == "round_robin" and division.status == "pool_play":
        pending = session.scalar(
            select(Match.id)
            .where(
                Match.division_id == division.id,
                Match.stage == "pool",
                Match.status.not_in(("completed", "forfeited")),
            )
            .limit(1)
        )
        if pending is None:
            division.status = "completed"
            division.updated_at = now
    if division.status == "knockout":
        pending = session.scalar(
            select(Match.id)
            .where(
                Match.division_id == division.id,
                Match.stage.in_(("knockout", "third_place")),
                Match.status.not_in(("completed", "forfeited")),
            )
            .limit(1)
        )
        if pending is None:
            division.status = "completed"
            division.updated_at = now
    divisions = list(
        session.scalars(
            select(Division).where(Division.tournament_id == tournament.id)
        ).all()
    )
    if divisions and all(item.status == "completed" for item in divisions):
        tournament.status = "completed"
        tournament.updated_at = now


def _advance_withdrawn_entries(session: Session, division: Division) -> None:
    while True:
        withdrawn_ids = set(
            session.scalars(
                select(Entry.id).where(
                    Entry.division_id == division.id,
                    Entry.status == "withdrawn",
                )
            ).all()
        )
        if not withdrawn_ids:
            return
        candidates = list(
            session.scalars(
                select(Match)
            .where(
                Match.division_id == division.id,
                Match.status.in_(("pending", "ready")),
                Match.entry_a_id.is_not(None),
                Match.entry_b_id.is_not(None),
            )
            .order_by(Match.round_number, Match.position, Match.id)
            ).all()
        )
        candidate = next(
            (
                item
                for item in candidates
                if (item.entry_a_id in withdrawn_ids)
                != (item.entry_b_id in withdrawn_ids)
            ),
            None,
        )
        if candidate is None:
            return
        retiring = (
            candidate.entry_a_id
            if candidate.entry_a_id in withdrawn_ids
            else candidate.entry_b_id
        )
        if retiring is None or candidate.entry_a_id is None or candidate.entry_b_id is None:
            return
        result = engine_forfeit(
            candidate.id,
            candidate.entry_a_id,
            candidate.entry_b_id,
            retiring,
            division.forfeit_score_winner,
            division.forfeit_score_loser,
        )
        _save_result(
            session,
            candidate,
            result.games,
            status="forfeited",
            winner_entry_id=result.winner_entry_id,
            forfeit_by_entry_id=retiring,
        )
        if candidate.stage in {"knockout", "third_place"}:
            _recompute_bracket(
                session,
                division.id,
                candidate.id,
                result.winner_entry_id,
                result.loser_entry_id,
            )


def _discard_locked_division(
    session: Session,
    division: Division,
    tournament: Tournament,
) -> None:
    draft = session.scalar(
        select(DrawDraft)
        .where(DrawDraft.division_id == division.id, DrawDraft.status == "locked")
        .order_by(DrawDraft.id.desc())
    )
    if draft is not None:
        before = {"draw_id": draft.id, "status": draft.status}
        draft.status = "discarded"
        draft.updated_at = utc_now()
        record_audit(
            session,
            action="draw_discarded",
            entity_type="division",
            entity_id=division.id,
            before=before,
            after={"draw_id": draft.id, "status": "discarded"},
            tournament_id=tournament.id,
        )
    session.execute(delete(Match).where(Match.division_id == division.id))
    pool_ids = select(Pool.id).where(Pool.division_id == division.id)
    session.execute(delete(PoolEntry).where(PoolEntry.pool_id.in_(pool_ids)))
    session.execute(delete(Pool).where(Pool.division_id == division.id))
    division.status = "setup"
    division.updated_at = utc_now()


def _match_snapshot(session: Session, match: Match) -> dict[str, object]:
    games = session.scalars(
        select(Game).where(Game.match_id == match.id).order_by(Game.game_number)
    ).all()
    return {
        "status": match.status,
        "entry_a_id": match.entry_a_id,
        "entry_b_id": match.entry_b_id,
        "winner_entry_id": match.winner_entry_id,
        "forfeit_by_entry_id": match.forfeit_by_entry_id,
        "games": [
            {
                "game_number": game.game_number,
                "a": game.score_a,
                "b": game.score_b,
                "is_forfeit": game.is_forfeit,
            }
            for game in games
        ],
    }
