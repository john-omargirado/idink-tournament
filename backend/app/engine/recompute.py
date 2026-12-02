from typing import Sequence

from backend.app.engine.scoring import forfeit_match, retire_match
from backend.app.engine.types import MatchResult


def withdraw_remaining_matches(
    entry_id: int,
    matches: Sequence[MatchResult],
    forfeit_score_winner: int,
    forfeit_score_loser: int,
) -> tuple[MatchResult, ...]:
    updated: list[MatchResult] = []
    for match in matches:
        if (
            entry_id not in {match.entry_a_id, match.entry_b_id}
            or match.status not in {"pending", "ready", "in_progress"}
        ):
            updated.append(match)
            continue
        if match.status == "in_progress":
            result = retire_match(
                match.match_id,
                match.entry_a_id,
                match.entry_b_id,
                entry_id,
                forfeit_score_winner,
                forfeit_score_loser,
                match.games,
            )
        else:
            result = forfeit_match(
                match.match_id,
                match.entry_a_id,
                match.entry_b_id,
                entry_id,
                forfeit_score_winner,
                forfeit_score_loser,
            )
        updated.append(result)
    return tuple(updated)
