from typing import Sequence

from backend.app.engine.types import GameScore, MatchResult, RoundRule, ScoringRule


def resolve_scoring_rule(
    stage: str,
    round_number: int,
    is_final: bool,
    round_rules: Sequence[RoundRule],
    division_default: ScoringRule,
) -> ScoringRule:
    stage_rules = [rule for rule in round_rules if rule.stage == stage]
    if is_final:
        final_rules = [rule for rule in stage_rules if rule.is_final]
        if final_rules:
            return _single_rule(final_rules, "final")
    specific_round_rules = [
        rule
        for rule in stage_rules
        if not rule.is_final and rule.round_number == round_number
    ]
    if specific_round_rules:
        return _single_rule(specific_round_rules, "round")
    stage_defaults = [
        rule
        for rule in stage_rules
        if not rule.is_final and rule.round_number is None
    ]
    if stage_defaults:
        return _single_rule(stage_defaults, "stage")
    return division_default


def validate_match_score(
    games: Sequence[GameScore],
    rule: ScoringRule,
) -> int:
    _validate_rule(rule)
    if not games or len(games) > rule.best_of:
        raise ValueError("The number of games must fit the best-of rule.")
    game_wins = [0, 0]
    for index, game in enumerate(games):
        if game.is_forfeit:
            raise ValueError("Forfeit scores must use the forfeit flow.")
        if game.score_a < 0 or game.score_b < 0:
            raise ValueError("Scores cannot be negative.")
        if game.score_a == game.score_b:
            raise ValueError("A game cannot end in a tie.")
        if abs(game.score_a - game.score_b) < rule.win_by:
            raise ValueError("The winning score must satisfy the win-by rule.")
        winner_index = 0 if game.score_a > game.score_b else 1
        winner_score = max(game.score_a, game.score_b)
        if winner_score < rule.points_to_win:
            raise ValueError("The winning score is below points-to-win.")
        game_wins[winner_index] += 1
        if max(game_wins) > rule.best_of // 2 and index != len(games) - 1:
            raise ValueError("Games cannot continue after a match is decided.")
    if game_wins[0] == game_wins[1] or max(game_wins) <= rule.best_of // 2:
        raise ValueError("The scores do not decide the match.")
    return 0 if game_wins[0] > game_wins[1] else 1


def forfeit_match(
    match_id: int,
    entry_a_id: int,
    entry_b_id: int,
    forfeit_by_entry_id: int,
    winner_score: int,
    loser_score: int,
    completed_games: Sequence[GameScore] = (),
) -> MatchResult:
    if entry_a_id == entry_b_id:
        raise ValueError("A match requires two different entries.")
    if forfeit_by_entry_id not in {entry_a_id, entry_b_id}:
        raise ValueError("Forfeiting entry must be one of the match entries.")
    if winner_score <= loser_score or loser_score < 0:
        raise ValueError("Forfeit winner score must exceed a non-negative loser score.")
    if any(game.is_forfeit for game in completed_games):
        raise ValueError("Completed games cannot already be marked as forfeits.")
    winner_id = entry_b_id if forfeit_by_entry_id == entry_a_id else entry_a_id
    if winner_id == entry_a_id:
        forfeit_game = GameScore(winner_score, loser_score, is_forfeit=True)
    else:
        forfeit_game = GameScore(loser_score, winner_score, is_forfeit=True)
    return MatchResult(
        match_id=match_id,
        entry_a_id=entry_a_id,
        entry_b_id=entry_b_id,
        games=tuple(completed_games) + (forfeit_game,),
        status="forfeited",
        forfeit_by_entry_id=forfeit_by_entry_id,
    )


def retire_match(
    match_id: int,
    entry_a_id: int,
    entry_b_id: int,
    retiring_entry_id: int,
    winner_score: int,
    loser_score: int,
    completed_games: Sequence[GameScore],
) -> MatchResult:
    return forfeit_match(
        match_id,
        entry_a_id,
        entry_b_id,
        retiring_entry_id,
        winner_score,
        loser_score,
        completed_games,
    )


def _validate_rule(rule: ScoringRule) -> None:
    if rule.points_to_win < 1:
        raise ValueError("Points-to-win must be positive.")
    if rule.win_by < 0:
        raise ValueError("Win-by cannot be negative.")
    if rule.best_of not in {1, 3}:
        raise ValueError("Best-of must be one or three.")


def _single_rule(rules: Sequence[RoundRule], priority: str) -> ScoringRule:
    if len(rules) != 1:
        raise ValueError(f"Only one {priority} scoring rule may match.")
    return rules[0].rule
