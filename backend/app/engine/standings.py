from collections import defaultdict
from math import isfinite
from typing import Sequence

from backend.app.engine.types import Entry, MatchResult, PoolStanding, Standing


def calculate_standings(
    entries: Sequence[Entry],
    matches: Sequence[MatchResult],
    diff_cap: int | None = None,
) -> tuple[Standing, ...]:
    entry_ids = tuple(entry.id for entry in entries)
    if len(set(entry_ids)) != len(entry_ids):
        raise ValueError("Entry IDs must be unique.")
    if diff_cap is not None and diff_cap < 1:
        raise ValueError("Differential cap must be positive.")
    if any(not isfinite(entry.random_tiebreak) for entry in entries):
        raise ValueError("Stored random tiebreak values must be finite.")
    tie_values = {entry.id: entry.random_tiebreak for entry in entries}

    wins = dict.fromkeys(entry_ids, 0)
    losses = dict.fromkeys(entry_ids, 0)
    differential = dict.fromkeys(entry_ids, 0)
    points = dict.fromkeys(entry_ids, 0)
    game_counts = dict.fromkeys(entry_ids, 0)
    counted_matches: list[MatchResult] = []
    for match in matches:
        if match.status not in {"completed", "forfeited"}:
            continue
        if match.entry_a_id not in wins or match.entry_b_id not in wins:
            raise ValueError("Every match entry must be included in entry_ids.")
        counted_matches.append(match)
        winner_id = _match_winner(match)
        loser_id = (
            match.entry_b_id if winner_id == match.entry_a_id else match.entry_a_id
        )
        wins[winner_id] += 1
        losses[loser_id] += 1
        for game in match.games:
            if game.is_forfeit:
                continue
            raw_diff = game.score_a - game.score_b
            counted_diff = (
                max(-diff_cap, min(diff_cap, raw_diff))
                if diff_cap is not None
                else raw_diff
            )
            differential[match.entry_a_id] += counted_diff
            differential[match.entry_b_id] -= counted_diff
            points[match.entry_a_id] += game.score_a
            points[match.entry_b_id] += game.score_b
            game_counts[match.entry_a_id] += 1
            game_counts[match.entry_b_id] += 1

    matches_by_wins: dict[int, list[int]] = defaultdict(list)
    for entry_id in entry_ids:
        matches_by_wins[wins[entry_id]].append(entry_id)

    ordered: list[tuple[int, str]] = []
    for win_count in sorted(matches_by_wins, reverse=True):
        group = matches_by_wins[win_count]
        if len(group) == 1:
            ordered.append((group[0], "wins"))
        else:
            ordered.extend(
                _resolve_tied_group(
                    group,
                    counted_matches,
                    differential,
                    points,
                    tie_values,
                )
            )

    total_matches = {entry_id: wins[entry_id] + losses[entry_id] for entry_id in entry_ids}
    return tuple(
        Standing(
            entry_id=entry_id,
            wins=wins[entry_id],
            losses=losses[entry_id],
            win_percentage=(
                wins[entry_id] / total_matches[entry_id]
                if total_matches[entry_id]
                else 0.0
            ),
            point_differential=differential[entry_id],
            points_scored=points[entry_id],
            games_counted=game_counts[entry_id],
            tiebreak_reason=reason,
        )
        for entry_id, reason in ordered
    )


def seed_across_pools(standings: Sequence[PoolStanding]) -> tuple[int, ...]:
    if len({item.entry_id for item in standings}) != len(standings):
        raise ValueError("Entry IDs must be unique.")
    if any(
        not all(
            isfinite(value)
            for value in (
                item.win_percentage,
                item.average_point_differential_per_game,
                item.average_points_per_game,
                item.random_tiebreak,
            )
        )
        for item in standings
    ):
        raise ValueError("Pool seeding metrics must be finite.")
    return tuple(
        item.entry_id
        for item in sorted(
            standings,
            key=lambda item: (
                item.position,
                -item.win_percentage,
                -item.average_point_differential_per_game,
                -item.average_points_per_game,
                item.random_tiebreak,
                item.pool_index,
                item.entry_id,
            ),
        )
    )


def _resolve_tied_group(
    entry_ids: Sequence[int],
    matches: Sequence[MatchResult],
    differential: dict[int, int],
    points: dict[int, int],
    random_tiebreaks: dict[int, float],
) -> list[tuple[int, str]]:
    head_to_head_wins = dict.fromkeys(entry_ids, 0)
    tied_entries = set(entry_ids)
    for match in matches:
        if match.entry_a_id in tied_entries and match.entry_b_id in tied_entries:
            head_to_head_wins[_match_winner(match)] += 1
    if len(set(head_to_head_wins.values())) > 1:
        groups: dict[int, list[int]] = defaultdict(list)
        for entry_id, head_to_head_count in head_to_head_wins.items():
            groups[head_to_head_count].append(entry_id)
        resolved: list[tuple[int, str]] = []
        for count in sorted(groups, reverse=True):
            group = groups[count]
            if len(group) == 1:
                resolved.append((group[0], "head-to-head"))
            else:
                resolved.extend(
                    _resolve_tied_group(
                        group,
                        matches,
                        differential,
                        points,
                        random_tiebreaks,
                    )
                )
        return resolved

    return _rank_by_metric(
        entry_ids,
        differential,
        points,
        random_tiebreaks,
    )


def _rank_by_metric(
    entry_ids: Sequence[int],
    differential: dict[int, int],
    points: dict[int, int],
    random_tiebreaks: dict[int, float],
) -> list[tuple[int, str]]:
    groups: dict[int, list[int]] = defaultdict(list)
    for entry_id in entry_ids:
        groups[differential[entry_id]].append(entry_id)
    ranked: list[tuple[int, str]] = []
    for value in sorted(groups, reverse=True):
        group = groups[value]
        if len(group) == 1:
            ranked.append((group[0], "point differential"))
            continue
        points_groups: dict[int, list[int]] = defaultdict(list)
        for entry_id in group:
            points_groups[points[entry_id]].append(entry_id)
        for points_value in sorted(points_groups, reverse=True):
            points_group = points_groups[points_value]
            if len(points_group) == 1:
                ranked.append((points_group[0], "points scored"))
                continue
            ranked.extend(
                (entry_id, "random draw")
                for entry_id in sorted(
                    points_group,
                    key=lambda item: (random_tiebreaks[item], item),
                )
            )
    return ranked


def _match_winner(match: MatchResult) -> int:
    if match.forfeit_by_entry_id is not None:
        if match.forfeit_by_entry_id == match.entry_a_id:
            return match.entry_b_id
        if match.forfeit_by_entry_id == match.entry_b_id:
            return match.entry_a_id
        raise ValueError("Forfeiting entry must be one of the match entries.")
    game_wins = {match.entry_a_id: 0, match.entry_b_id: 0}
    for game in match.games:
        if game.score_a == game.score_b:
            raise ValueError("A completed game cannot end in a tie.")
        game_wins[
            match.entry_a_id if game.score_a > game.score_b else match.entry_b_id
        ] += 1
    if game_wins[match.entry_a_id] == game_wins[match.entry_b_id]:
        raise ValueError("A completed match must have a winner.")
    return max(game_wins, key=game_wins.__getitem__)
