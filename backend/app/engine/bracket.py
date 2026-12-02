from dataclasses import replace
from typing import Sequence

from backend.app.engine.types import BracketMatch, RecomputeResult


def generate_bracket(
    seed_order: Sequence[int],
    third_place_match: bool = False,
) -> tuple[BracketMatch, ...]:
    if len(seed_order) < 2:
        raise ValueError("A knockout bracket requires at least two entries.")
    if len(set(seed_order)) != len(seed_order):
        raise ValueError("Entry IDs must be unique.")

    bracket_size = 1 << (len(seed_order) - 1).bit_length()
    slot_seeds = _seed_slots(bracket_size)
    slots: list[int | None] = [
        seed_order[seed - 1] if seed <= len(seed_order) else None
        for seed in slot_seeds
    ]
    matches: list[BracketMatch] = []
    next_id = 1
    previous_round: list[BracketMatch] = []
    for position in range(bracket_size // 2):
        entry_a_id, entry_b_id = slots[position * 2 : position * 2 + 2]
        is_bye = (entry_a_id is None) != (entry_b_id is None)
        if entry_b_id is None:
            winner_id = entry_a_id
        elif entry_a_id is None:
            winner_id = entry_b_id
        else:
            winner_id = None
        match = BracketMatch(
            id=next_id,
            round_number=1,
            position=position + 1,
            stage="knockout",
            entry_a_id=entry_a_id,
            entry_b_id=entry_b_id,
            is_bye=is_bye,
            winner_entry_id=winner_id,
        )
        matches.append(match)
        previous_round.append(match)
        next_id += 1

    round_number = 2
    while len(previous_round) > 1:
        current_round: list[BracketMatch] = []
        for position in range(len(previous_round) // 2):
            source_a, source_b = previous_round[position * 2 : position * 2 + 2]
            match = BracketMatch(
                id=next_id,
                round_number=round_number,
                position=position + 1,
                stage="knockout",
                entry_a_id=source_a.winner_entry_id,
                entry_b_id=source_b.winner_entry_id,
                source_a_match_id=source_a.id,
                source_a_kind="winner",
                source_b_match_id=source_b.id,
                source_b_kind="winner",
            )
            matches.append(match)
            current_round.append(match)
            next_id += 1
        previous_round = current_round
        round_number += 1

    semifinal_matches = [
        match
        for match in matches
        if match.round_number == round_number - 2
        and match.stage == "knockout"
        and not match.is_bye
    ]
    if third_place_match and len(semifinal_matches) == 2:
        first, second = semifinal_matches
        matches.append(
            BracketMatch(
                id=next_id,
                round_number=1,
                position=1,
                stage="third_place",
                source_a_match_id=first.id,
                source_a_kind="loser",
                source_b_match_id=second.id,
                source_b_kind="loser",
            )
        )
    return tuple(matches)


def recompute_bracket(
    matches: Sequence[BracketMatch],
    changed_match_id: int,
    winner_entry_id: int | None,
    loser_entry_id: int | None,
) -> RecomputeResult:
    match_by_id = {match.id: match for match in matches}
    if len(match_by_id) != len(matches):
        raise ValueError("Bracket match IDs must be unique.")
    changed = match_by_id.get(changed_match_id)
    if changed is None:
        raise ValueError("Changed match was not found.")
    if winner_entry_id is not None and winner_entry_id not in {
        changed.entry_a_id,
        changed.entry_b_id,
    }:
        raise ValueError("Winner must be one of the changed match entries.")
    if loser_entry_id is not None and loser_entry_id not in {
        changed.entry_a_id,
        changed.entry_b_id,
    }:
        raise ValueError("Loser must be one of the changed match entries.")
    if winner_entry_id is not None and winner_entry_id == loser_entry_id:
        raise ValueError("Winner and loser must be different entries.")

    match_by_id[changed_match_id] = _replace_result(
        changed,
        winner_entry_id,
        loser_entry_id,
    )
    queue = [changed_match_id]
    affected: set[int] = set()
    while queue:
        source_id = queue.pop(0)
        source = match_by_id[source_id]
        for dependent in tuple(match_by_id.values()):
            updated = dependent
            if dependent.source_a_match_id == source_id:
                updated = _update_feed(
                    updated,
                    "a",
                    _feed_value(source, dependent.source_a_kind),
                )
            if dependent.source_b_match_id == source_id:
                updated = _update_feed(
                    updated,
                    "b",
                    _feed_value(source, dependent.source_b_kind),
                )
            if updated != dependent:
                updated = _replace_result(updated, None, None)
                match_by_id[updated.id] = updated
                affected.add(updated.id)
                queue.append(updated.id)

    ordered_matches = tuple(match_by_id[match.id] for match in matches)
    affected_match_ids = tuple(
        match.id
        for match in sorted(
            (match_by_id[item] for item in affected),
            key=lambda match: (match.round_number, match.position, match.id),
        )
    )
    return RecomputeResult(ordered_matches, affected_match_ids)


def _seed_slots(bracket_size: int) -> list[int]:
    slots = [1, 2]
    size = 2
    while size < bracket_size:
        next_size = size * 2
        slots = [
            seed_position
            for seed in slots
            for seed_position in (seed, next_size + 1 - seed)
        ]
        size = next_size
    return slots


def _feed_value(match: BracketMatch, kind: str | None) -> int | None:
    if kind == "winner":
        return match.winner_entry_id
    if kind == "loser":
        return match.loser_entry_id
    return None


def _update_feed(
    match: BracketMatch,
    slot: str,
    entry_id: int | None,
) -> BracketMatch:
    if slot == "a":
        return replace(match, entry_a_id=entry_id)
    return replace(match, entry_b_id=entry_id)


def _replace_result(
    match: BracketMatch,
    winner_entry_id: int | None,
    loser_entry_id: int | None,
) -> BracketMatch:
    return replace(
        match,
        winner_entry_id=winner_entry_id,
        loser_entry_id=loser_entry_id,
    )
