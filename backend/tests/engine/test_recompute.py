from dataclasses import replace

from backend.app.engine import (
    BracketMatch,
    Entry,
    GameScore,
    MatchResult,
    draw_pools,
    eligible_entry_ids,
    generate_bracket,
    recompute_bracket,
    withdraw_remaining_matches,
)


def test_score_edit_recomputes_dependent_feeds_and_invalidates_results() -> None:
    matches = list(generate_bracket((1, 2, 3, 4)))
    first, second, final = matches
    matches[0] = _with_result(matches[0], winner=1, loser=4)
    matches[1] = _with_result(matches[1], winner=2, loser=3)
    matches[2] = _with_result(
        replace(matches[2], entry_a_id=1, entry_b_id=2),
        winner=1,
        loser=2,
    )

    recomputed = recompute_bracket(
        matches,
        changed_match_id=first.id,
        winner_entry_id=4,
        loser_entry_id=1,
    )
    updated_final = next(match for match in recomputed.matches if match.id == final.id)

    assert recomputed.affected_match_ids == (final.id,)
    assert (updated_final.entry_a_id, updated_final.entry_b_id) == (4, 2)
    assert updated_final.winner_entry_id is None
    assert updated_final.loser_entry_id is None


def test_same_winner_does_not_change_downstream_matches() -> None:
    matches = list(generate_bracket((1, 2, 3, 4)))
    first = matches[0]
    matches[0] = _with_result(first, winner=first.entry_a_id, loser=first.entry_b_id)
    matches[1] = _with_result(
        matches[1],
        winner=matches[1].entry_a_id,
        loser=matches[1].entry_b_id,
    )
    final = replace(
        matches[-1],
        entry_a_id=matches[0].winner_entry_id,
        entry_b_id=matches[1].winner_entry_id,
    )
    matches[-1] = final
    matches[-1] = _with_result(final, winner=1, loser=2)

    recomputed = recompute_bracket(
        matches,
        changed_match_id=matches[0].id,
        winner_entry_id=first.entry_a_id,
        loser_entry_id=first.entry_b_id,
    )

    assert recomputed.affected_match_ids == ()


def test_withdrawal_before_lock_filters_entry_before_draw_creation() -> None:
    entries = [
        Entry(1, 0.1),
        Entry(2, 0.2, status="withdrawn"),
        Entry(3, 0.3),
        Entry(4, 0.4),
        Entry(5, 0.5),
        Entry(6, 0.6),
        Entry(7, 0.7),
    ]
    active_ids = eligible_entry_ids(entries)

    draw = draw_pools(active_ids, pool_count=2, seed=16)

    assert 2 not in {step.entry_id for step in draw.steps}
    assert len(draw.steps) == 6


def test_withdrawal_after_lock_forfeits_unplayed_matches_but_keeps_completed() -> None:
    matches = (
        MatchResult(1, 1, 2, (), status="ready"),
        MatchResult(2, 1, 3, (), status="pending"),
        MatchResult(3, 1, 4, (GameScore(11, 8),), status="in_progress"),
        MatchResult(4, 1, 5, (GameScore(11, 9),), status="completed"),
    )

    updated = withdraw_remaining_matches(1, matches, 11, 0)

    assert updated[0].status == "forfeited"
    assert updated[0].forfeit_by_entry_id == 1
    assert updated[1].status == "forfeited"
    assert updated[2].status == "forfeited"
    assert updated[2].games == (
        GameScore(11, 8),
        GameScore(0, 11, is_forfeit=True),
    )
    assert updated[3] == matches[3]


def _with_result(
    match: BracketMatch,
    *,
    winner: int | None,
    loser: int | None,
) -> BracketMatch:
    return replace(match, winner_entry_id=winner, loser_entry_id=loser)
