import json
import secrets
from random import Random

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from backend.app.api.errors import ApiError
from backend.app.engine import (
    DrawSequence,
    default_pool_count,
    draw_pools,
    generate_round_robin,
)
from backend.app.models.division import Division
from backend.app.models.draw_draft import DrawDraft
from backend.app.models.entry import Entry
from backend.app.models.game import Game
from backend.app.models.match import Match
from backend.app.models.pool import Pool
from backend.app.models.pool_entry import PoolEntry
from backend.app.schemas.draw import (
    DrawEntry,
    DrawPoolCard,
    DrawProgress,
    DrawStepResponse,
)
from backend.app.services.audit_service import record_audit, utc_now
from backend.app.services.tournament_service import get_division, get_tournament


def start_draw(session: Session, division_id: int) -> DrawProgress:
    division = get_division(session, division_id)
    if division.format != "pools_knockout" or division.status != "setup":
        raise ApiError(409, "draw_not_available", "This division cannot start a draw.")
    if _current_draft(session, division_id) is not None:
        raise ApiError(409, "draw_exists", "A draw is already open for this division.")
    entries = _active_entries(session, division_id)
    if len(entries) < 6:
        raise ApiError(409, "draw_requires_six_pairs", "A pool draw requires six pairs.")
    pool_count = min(4, max(2, default_pool_count(len(entries))))
    seed = str(secrets.randbits(64))
    sequence = draw_pools([entry.id for entry in entries], pool_count, seed)
    now = utc_now()
    draft = DrawDraft(
        division_id=division_id,
        seed=seed,
        pool_count=sequence.pool_count,
        pool_sizes_json=json.dumps(sequence.pool_sizes),
        sequence_json=_sequence_json(sequence),
        revealed_count=0,
        adjusted_pools_json=None,
        status="in_progress",
        created_at=now,
        updated_at=now,
    )
    session.add(draft)
    session.flush()
    tournament = get_tournament(session, division.tournament_id)
    record_audit(
        session,
        action="draw_started",
        entity_type="division",
        entity_id=division.id,
        after={"draw_id": draft.id, "seed": seed, "pool_count": pool_count},
        tournament_id=tournament.id,
    )
    session.commit()
    return _progress(session, draft)


def get_draw(session: Session, division_id: int) -> DrawProgress:
    get_division(session, division_id)
    draft = _latest_draft(session, division_id)
    if draft is None:
        raise ApiError(404, "draw_not_found", "No draw exists for this division.")
    return _progress(session, draft)


def reveal_next(session: Session, division_id: int) -> DrawStepResponse:
    draft = _open_draft(session, division_id)
    steps = _sequence_steps(draft)
    revealed_count = draft.revealed_count
    if draft.status != "in_progress" or revealed_count >= len(steps):
        raise ApiError(409, "draw_complete", "There are no unrevealed pairs.")

    step = steps[revealed_count]
    sizes = json.loads(draft.pool_sizes_json)
    remaining = list(sizes)
    for previous in steps[:revealed_count]:
        remaining[previous["pool_index"]] -= 1
    open_pools = [
        _pool_name(index)
        for index, remaining_slots in enumerate(remaining)
        if remaining_slots > 0
    ]
    entry = session.get(Entry, step["entry_id"])
    if entry is None:
        raise ApiError(409, "draw_entry_missing", "A drawn pair no longer exists.")
    next_count = revealed_count + 1
    result = session.execute(
        update(DrawDraft)
        .where(
            DrawDraft.id == draft.id,
            DrawDraft.status == "in_progress",
            DrawDraft.revealed_count == revealed_count,
        )
        .values(
            revealed_count=next_count,
            status="complete" if next_count == len(steps) else "in_progress",
            updated_at=utc_now(),
        )
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        session.rollback()
        raise ApiError(409, "draw_changed", "The draw was advanced by another request.")
    session.commit()
    return DrawStepResponse(
        step=step["step"],
        entry=DrawEntry(id=entry.id, display_name=entry.display_name),
        pool_index=step["pool_index"],
        pool_name=_pool_name(step["pool_index"]),
        open_pools=open_pools,
    )


def reveal_all(session: Session, division_id: int) -> DrawProgress:
    draft = _open_draft(session, division_id)
    if draft.status != "in_progress":
        raise ApiError(409, "draw_complete", "The draw has already been revealed.")
    step_count = len(_sequence_steps(draft))
    result = session.execute(
        update(DrawDraft)
        .where(
            DrawDraft.id == draft.id,
            DrawDraft.status == "in_progress",
            DrawDraft.revealed_count == draft.revealed_count,
        )
        .values(
            revealed_count=step_count,
            status="complete",
            updated_at=utc_now(),
        )
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        session.rollback()
        raise ApiError(409, "draw_changed", "The draw was advanced by another request.")
    session.commit()
    return get_draw(session, division_id)


def restart_draw(
    session: Session,
    division_id: int,
    *,
    confirm: bool,
) -> DrawProgress:
    if not confirm:
        raise ApiError(409, "confirmation_required", "Confirm before restarting the draw.")
    division = get_division(session, division_id)
    if division.status != "setup":
        raise ApiError(409, "division_locked", "A locked division cannot restart its draw.")
    old_draft = _open_draft(session, division_id)
    if old_draft.status not in {"in_progress", "complete"}:
        raise ApiError(409, "draw_not_restartable", "This draw cannot be restarted.")
    entries = _active_entries(session, division_id)
    seed = str(secrets.randbits(64))
    sequence = draw_pools(
        [entry.id for entry in entries],
        old_draft.pool_count,
        seed,
    )
    now = utc_now()
    old_draft.status = "discarded"
    old_draft.updated_at = now
    draft = DrawDraft(
        division_id=division_id,
        seed=seed,
        pool_count=sequence.pool_count,
        pool_sizes_json=json.dumps(sequence.pool_sizes),
        sequence_json=_sequence_json(sequence),
        revealed_count=0,
        adjusted_pools_json=None,
        status="in_progress",
        created_at=now,
        updated_at=now,
    )
    session.add(draft)
    session.flush()
    tournament = get_tournament(session, division.tournament_id)
    record_audit(
        session,
        action="draw_restarted",
        entity_type="division",
        entity_id=division.id,
        before={"draw_id": old_draft.id, "seed": old_draft.seed},
        after={"draw_id": draft.id, "seed": seed},
        tournament_id=tournament.id,
    )
    session.commit()
    return _progress(session, draft)


def adjust_draw(
    session: Session,
    division_id: int,
    pools: list[list[int]],
) -> DrawProgress:
    division = get_division(session, division_id)
    draft = _open_draft(session, division_id)
    if draft.status != "complete" or draft.revealed_count != len(_sequence_steps(draft)):
        raise ApiError(409, "draw_not_complete", "Reveal every pair before adjusting pools.")
    active_ids = {entry.id for entry in _active_entries(session, division_id)}
    pool_sizes = json.loads(draft.pool_sizes_json)
    if len(pools) != draft.pool_count or len(pools) != len(pool_sizes):
        raise ApiError(422, "invalid_pool_count", "The adjustment must keep the pool count.")
    flattened = [entry_id for pool in pools for entry_id in pool]
    if (
        len(flattened) != len(set(flattened))
        or set(flattened) != active_ids
        or any(not pool for pool in pools)
    ):
        raise ApiError(
            422,
            "invalid_pool_members",
            "Every active pair must appear exactly once in the adjusted pools.",
        )
    actual_sizes = [len(pool) for pool in pools]
    if max(actual_sizes) - min(actual_sizes) > 1:
        raise ApiError(422, "unbalanced_pools", "Pool sizes may differ by at most one.")
    before = json.loads(draft.adjusted_pools_json) if draft.adjusted_pools_json else None
    draft.adjusted_pools_json = json.dumps(pools)
    draft.updated_at = utc_now()
    tournament = get_tournament(session, division.tournament_id)
    record_audit(
        session,
        action="pool_adjusted",
        entity_type="division",
        entity_id=division.id,
        before={"pools": before},
        after={"pools": pools},
        tournament_id=tournament.id,
    )
    session.commit()
    return get_draw(session, division_id)


def lock_division(session: Session, division_id: int) -> tuple[int, str, int]:
    division = get_division(session, division_id)
    if division.status != "setup":
        raise ApiError(409, "division_locked", "This division is already locked.")
    entries = _active_entries(session, division_id)
    if len(entries) < 2:
        raise ApiError(409, "not_enough_entries", "At least two pairs are required.")
    now = utc_now()
    if division.format == "pools_knockout":
        draft = _open_draft(session, division_id)
        if draft.status != "complete":
            raise ApiError(409, "draw_not_complete", "Reveal every pair before locking.")
        final_pools = _pool_membership(draft)
        if {entry_id for pool in final_pools for entry_id in pool} != {
            entry.id for entry in entries
        }:
            raise ApiError(409, "draw_entries_changed", "The draw no longer matches entries.")
        seed = draft.seed
    else:
        if _current_draft(session, division_id) is not None:
            raise ApiError(409, "draw_exists", "Discard the open draw before locking.")
        final_pools = []
        seed = str(secrets.randbits(64))

    _assign_missing_tiebreaks(entries, seed)
    pool_rows: list[Pool] = []
    if division.format == "pools_knockout":
        for pool_index, members in enumerate(final_pools):
            pool = Pool(
                division_id=division.id,
                name=_pool_name(pool_index),
                sort_order=pool_index,
            )
            session.add(pool)
            pool_rows.append(pool)
        session.flush()
        for pool, members in zip(pool_rows, final_pools, strict=True):
            for entry_id in members:
                session.add(PoolEntry(pool_id=pool.id, entry_id=entry_id))
            _add_round_robin_matches(
                session,
                division_id=division.id,
                entry_ids=members,
                pool_id=pool.id,
                now=now,
            )
        draft.status = "locked"
        draft.adjusted_pools_json = (
            json.dumps(final_pools) if draft.adjusted_pools_json else None
        )
        draft.updated_at = now
    else:
        _add_round_robin_matches(
            session,
            division_id=division.id,
            entry_ids=[entry.id for entry in entries],
            pool_id=None,
            now=now,
        )
    division.status = "locked"
    division.updated_at = now
    tournament = get_tournament(session, division.tournament_id)
    session.flush()
    total_matches = len(
        session.scalars(select(Match.id).where(Match.division_id == division.id)).all()
    )
    record_audit(
        session,
        action="division_locked",
        entity_type="division",
        entity_id=division.id,
        after={
            "status": division.status,
            "entry_count": len(entries),
            "match_count": total_matches,
        },
        tournament_id=tournament.id,
    )
    session.commit()
    return division.id, division.status, total_matches


def reopen_locked_division_for_late_entry(
    session: Session,
    division: Division,
) -> None:
    if division.status != "locked":
        raise ApiError(
            409,
            "division_not_late_entry_eligible",
            "Late entries are only allowed in a locked, unstarted division.",
        )
    matches = list(
        session.scalars(select(Match).where(Match.division_id == division.id)).all()
    )
    if any(match.status in {"in_progress", "completed", "forfeited"} for match in matches):
        raise ApiError(
            409,
            "division_already_started",
            "A division with an in-progress or scored match cannot accept a late entry.",
        )
    match_ids = [match.id for match in matches]
    if match_ids and session.scalar(
        select(Game.id).where(Game.match_id.in_(match_ids)).limit(1)
    ) is not None:
        raise ApiError(
            409,
            "division_already_scored",
            "A division with a score cannot accept a late entry.",
        )

    tournament = get_tournament(session, division.tournament_id)
    draft = session.scalar(
        select(DrawDraft)
        .where(DrawDraft.division_id == division.id, DrawDraft.status == "locked")
        .order_by(DrawDraft.id.desc())
    )
    if draft is not None:
        before = {"draw_id": draft.id, "seed": draft.seed, "status": draft.status}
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


def _active_entries(session: Session, division_id: int) -> list[Entry]:
    return list(
        session.scalars(
            select(Entry)
            .where(Entry.division_id == division_id, Entry.status == "active")
            .order_by(Entry.id)
        ).all()
    )


def _current_draft(session: Session, division_id: int) -> DrawDraft | None:
    return session.scalar(
        select(DrawDraft)
        .where(
            DrawDraft.division_id == division_id,
            DrawDraft.status.in_(("in_progress", "complete")),
        )
        .order_by(DrawDraft.id.desc())
    )


def _latest_draft(session: Session, division_id: int) -> DrawDraft | None:
    return session.scalar(
        select(DrawDraft)
        .where(
            DrawDraft.division_id == division_id,
            DrawDraft.status != "discarded",
        )
        .order_by(DrawDraft.id.desc())
    )


def _open_draft(session: Session, division_id: int) -> DrawDraft:
    draft = _current_draft(session, division_id)
    if draft is None:
        raise ApiError(404, "draw_not_found", "No open draw exists for this division.")
    return draft


def _sequence_json(sequence: DrawSequence) -> str:
    return json.dumps(
        [
            {"step": step.step, "entry_id": step.entry_id, "pool_index": step.pool_index}
            for step in sequence.steps
        ]
    )


def _sequence_steps(draft: DrawDraft) -> list[dict[str, int]]:
    return json.loads(draft.sequence_json)


def _pool_membership(draft: DrawDraft) -> list[list[int]]:
    if draft.adjusted_pools_json:
        return json.loads(draft.adjusted_pools_json)
    pools: list[list[int]] = [[] for _ in range(draft.pool_count)]
    for step in _sequence_steps(draft):
        pools[step["pool_index"]].append(step["entry_id"])
    return pools


def _progress(session: Session, draft: DrawDraft) -> DrawProgress:
    steps = _sequence_steps(draft)
    names = {
        entry.id: entry.display_name
        for entry in session.scalars(
            select(Entry).where(
                Entry.id.in_([step["entry_id"] for step in steps])
            )
        ).all()
    }
    revealed_steps = [
        DrawStepResponse(
            step=step["step"],
            entry=DrawEntry(
                id=step["entry_id"],
                display_name=names[step["entry_id"]],
            ),
            pool_index=step["pool_index"],
            pool_name=_pool_name(step["pool_index"]),
            open_pools=_open_pools(draft, steps, step["step"] - 1),
        )
        for step in steps[: draft.revealed_count]
    ]
    pool_members = _pool_membership(draft)
    if draft.status == "in_progress":
        pool_members = [[] for _ in range(draft.pool_count)]
        for step in steps[: draft.revealed_count]:
            pool_members[step["pool_index"]].append(step["entry_id"])
    cards = [
        DrawPoolCard(
            pool_index=index,
            name=_pool_name(index),
            size=(
                len(members)
                if draft.adjusted_pools_json
                else json.loads(draft.pool_sizes_json)[index]
            ),
            entries=[
                DrawEntry(id=entry_id, display_name=names[entry_id])
                for entry_id in members
            ],
        )
        for index, members in enumerate(pool_members)
    ]
    return DrawProgress(
        draft_id=draft.id,
        status=draft.status,
        pool_count=draft.pool_count,
        pool_sizes=json.loads(draft.pool_sizes_json),
        revealed_count=draft.revealed_count,
        remaining_count=len(steps) - draft.revealed_count,
        steps=revealed_steps,
        pools=cards,
    )


def _open_pools(
    draft: DrawDraft,
    steps: list[dict[str, int]],
    prior_step_count: int,
) -> list[str]:
    remaining = list(json.loads(draft.pool_sizes_json))
    for step in steps[:prior_step_count]:
        remaining[step["pool_index"]] -= 1
    return [
        _pool_name(index)
        for index, count in enumerate(remaining)
        if count > 0
    ]


def _pool_name(index: int) -> str:
    return f"Pool {chr(ord('A') + index)}"


def _assign_missing_tiebreaks(entries: list[Entry], seed: str) -> None:
    rng = Random(seed)
    for entry in entries:
        if entry.random_tiebreak is None:
            entry.random_tiebreak = rng.random()


def _add_round_robin_matches(
    session: Session,
    *,
    division_id: int,
    entry_ids: list[int],
    pool_id: int | None,
    now: str,
) -> None:
    for position, (entry_a_id, entry_b_id) in enumerate(
        generate_round_robin(entry_ids),
        start=1,
    ):
        session.add(
            Match(
                division_id=division_id,
                stage="pool",
                pool_id=pool_id,
                round_number=1,
                position=position,
                entry_a_id=entry_a_id,
                entry_b_id=entry_b_id,
                is_bye=False,
                status="ready",
                ready_at=now,
                created_at=now,
                updated_at=now,
            )
        )
