import pytest

from backend.app.engine import (
    GameScore,
    RoundRule,
    ScoringRule,
    forfeit_match,
    resolve_scoring_rule,
    retire_match,
    validate_match_score,
)


DEFAULT_RULE = ScoringRule(points_to_win=11, win_by=2, best_of=1)


def test_scoring_rule_precedence_is_final_then_round_then_stage_then_default() -> None:
    rules = (
        RoundRule("knockout", ScoringRule(15, 2, 1)),
        RoundRule("knockout", ScoringRule(21, 2, 3), round_number=2),
        RoundRule("knockout", ScoringRule(15, 2, 3), is_final=True),
    )

    assert resolve_scoring_rule(
        "knockout", 2, True, rules, DEFAULT_RULE
    ) == ScoringRule(15, 2, 3)
    assert resolve_scoring_rule(
        "knockout", 2, False, rules, DEFAULT_RULE
    ) == ScoringRule(21, 2, 3)
    assert resolve_scoring_rule(
        "knockout", 1, False, rules, DEFAULT_RULE
    ) == ScoringRule(15, 2, 1)
    assert resolve_scoring_rule(
        "pool", 1, False, rules, DEFAULT_RULE
    ) == DEFAULT_RULE


@pytest.mark.parametrize(
    ("games", "rule", "winner_index"),
    [
        ((GameScore(11, 9),), DEFAULT_RULE, 0),
        (
            (GameScore(11, 8), GameScore(8, 11), GameScore(11, 9)),
            ScoringRule(11, 2, 3),
            0,
        ),
        ((GameScore(11, 10),), ScoringRule(11, 0, 1), 0),
    ],
)
def test_valid_match_score(
    games: tuple[GameScore, ...],
    rule: ScoringRule,
    winner_index: int,
) -> None:
    assert validate_match_score(games, rule) == winner_index


@pytest.mark.parametrize(
    ("games", "rule"),
    [
        ((GameScore(11, 10),), DEFAULT_RULE),
        ((GameScore(10, 8),), DEFAULT_RULE),
        ((GameScore(11, 11),), DEFAULT_RULE),
        ((GameScore(-1, 0),), DEFAULT_RULE),
        ((GameScore(11, 9), GameScore(11, 9)), DEFAULT_RULE),
        (
            (GameScore(11, 9), GameScore(11, 9), GameScore(11, 9)),
            ScoringRule(11, 2, 3),
        ),
    ],
)
def test_invalid_match_scores_raise_value_error(
    games: tuple[GameScore, ...],
    rule: ScoringRule,
) -> None:
    with pytest.raises(ValueError):
        validate_match_score(games, rule)


def test_forfeit_score_is_oriented_to_entries_and_flagged() -> None:
    result = forfeit_match(7, 11, 22, 22, winner_score=11, loser_score=0)

    assert result.winner_entry_id == 11
    assert result.loser_entry_id == 22
    assert result.forfeit_by_entry_id == 22
    assert result.games == (GameScore(11, 0, is_forfeit=True),)
    assert result.status == "forfeited"


def test_retirement_keeps_completed_games_and_adds_a_forfeit_game() -> None:
    completed = (GameScore(11, 8), GameScore(7, 11))

    result = retire_match(
        9,
        entry_a_id=4,
        entry_b_id=8,
        retiring_entry_id=4,
        winner_score=11,
        loser_score=0,
        completed_games=completed,
    )

    assert result.forfeit_by_entry_id == 4
    assert result.games == completed + (GameScore(0, 11, is_forfeit=True),)
