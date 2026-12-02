from backend.app.engine import (
    Entry,
    GameScore,
    MatchResult,
    PoolStanding,
    calculate_standings,
    retire_match,
    seed_across_pools,
)


def match(
    match_id: int,
    entry_a_id: int,
    entry_b_id: int,
    score_a: int,
    score_b: int,
    *,
    forfeit_by: int | None = None,
) -> MatchResult:
    return MatchResult(
        match_id=match_id,
        entry_a_id=entry_a_id,
        entry_b_id=entry_b_id,
        games=(GameScore(score_a, score_b, is_forfeit=forfeit_by is not None),),
        status="forfeited" if forfeit_by is not None else "completed",
        forfeit_by_entry_id=forfeit_by,
    )


def make_entries(entry_ids: tuple[int, ...], ties: dict[int, float]) -> tuple[Entry, ...]:
    return tuple(Entry(entry_id, ties[entry_id]) for entry_id in entry_ids)


def test_two_way_tie_uses_head_to_head() -> None:
    standings = calculate_standings(
        make_entries((1, 2, 3, 4), {1: 0.9, 2: 0.1, 3: 0.5, 4: 0.4}),
        (
            match(1, 1, 2, 11, 8),
            match(2, 1, 3, 5, 11),
            match(3, 1, 4, 11, 6),
            match(4, 2, 3, 11, 6),
            match(5, 2, 4, 11, 7),
            match(6, 3, 4, 8, 11),
        ),
    )

    assert [row.entry_id for row in standings[:2]] == [1, 2]
    assert [row.wins for row in standings[:2]] == [2, 2]
    assert standings[0].tiebreak_reason == "head-to-head"


def test_three_way_circular_tie_uses_point_differential() -> None:
    standings = calculate_standings(
        make_entries((1, 2, 3), {1: 0.1, 2: 0.2, 3: 0.3}),
        (
            match(1, 1, 2, 11, 9),
            match(2, 2, 3, 11, 9),
            match(3, 3, 1, 11, 7),
        ),
    )

    assert [row.entry_id for row in standings] == [3, 2, 1]
    assert [row.tiebreak_reason for row in standings] == [
        "point differential",
        "point differential",
        "point differential",
    ]


def test_circular_tie_falls_back_to_points_then_stored_random_draw() -> None:
    results = (
        match(1, 1, 2, 11, 10),
        match(2, 2, 3, 11, 10),
        match(3, 3, 1, 11, 10),
    )
    ties = {1: 0.3, 2: 0.1, 3: 0.2}

    first = calculate_standings(make_entries((1, 2, 3), ties), results)
    second = calculate_standings(make_entries((1, 2, 3), ties), results)

    assert first == second
    assert [row.entry_id for row in first] == [2, 3, 1]
    assert all(row.tiebreak_reason == "random draw" for row in first)


def test_points_scored_breaks_a_differential_tie() -> None:
    standings = calculate_standings(
        make_entries((1, 2, 3), {1: 0.1, 2: 0.2, 3: 0.3}),
        (
            match(1, 1, 2, 11, 9),
            match(2, 2, 3, 11, 9),
            match(3, 3, 1, 12, 10),
        ),
    )

    assert [row.entry_id for row in standings] == [1, 3, 2]
    assert standings[2].tiebreak_reason == "points scored"


def test_three_way_circular_tie_recomputes_only_among_tied_entries() -> None:
    results = [
        match(1, 1, 2, 11, 9),
        match(2, 2, 3, 11, 9),
        match(3, 3, 1, 11, 9),
    ]
    for next_match_id, (entry_a_id, entry_b_id) in enumerate(
        (
            (1, 4),
            (1, 5),
            (1, 6),
            (2, 4),
            (2, 5),
            (2, 6),
            (3, 4),
            (3, 5),
            (3, 6),
        ),
        start=4,
    ):
        results.append(match(next_match_id, entry_a_id, entry_b_id, 11, 5))
    results.extend(
        (match(13, 4, 5, 11, 9), match(14, 5, 6, 11, 9), match(15, 6, 4, 11, 9))
    )

    standings = calculate_standings(
        make_entries(
            (1, 2, 3, 4, 5, 6),
            {1: 0.3, 2: 0.1, 3: 0.2, 4: 0.4, 5: 0.5, 6: 0.6},
        ),
        results,
    )

    assert [row.entry_id for row in standings[:3]] == [2, 3, 1]
    assert [row.wins for row in standings[:3]] == [4, 4, 4]
    assert [row.tiebreak_reason for row in standings[:3]] == [
        "random draw",
        "random draw",
        "random draw",
    ]


def test_forfeits_count_for_wins_but_do_not_add_score_statistics() -> None:
    standings = calculate_standings(
        make_entries((1, 2), {1: 0.2, 2: 0.8}),
        (match(1, 1, 2, 11, 0, forfeit_by=2),),
    )

    assert standings[0].entry_id == 1
    assert standings[0].wins == 1
    assert standings[0].point_differential == 0
    assert standings[0].points_scored == 0
    assert standings[0].games_counted == 0


def test_all_forfeit_pool_uses_wins_then_stored_random_draw() -> None:
    standings = calculate_standings(
        tuple(Entry(entry_id, entry_id / 10) for entry_id in (1, 2, 3)),
        (
            match(1, 1, 2, 11, 0, forfeit_by=2),
            match(2, 2, 3, 11, 0, forfeit_by=3),
            match(3, 3, 1, 11, 0, forfeit_by=1),
        ),
    )

    assert [row.entry_id for row in standings] == [1, 2, 3]
    assert all(row.wins == row.losses == 1 for row in standings)
    assert all(row.point_differential == row.points_scored == 0 for row in standings)


def test_retirement_keeps_completed_game_stats_but_excludes_forfeit_score() -> None:
    retired_match = retire_match(
        1,
        entry_a_id=1,
        entry_b_id=2,
        retiring_entry_id=1,
        winner_score=11,
        loser_score=0,
        completed_games=(GameScore(11, 8), GameScore(7, 11)),
    )

    standings = calculate_standings(
        make_entries((1, 2), {1: 0.1, 2: 0.2}),
        (retired_match,),
    )

    assert standings[0].entry_id == 2
    assert standings[0].point_differential == 1
    assert standings[0].points_scored == 19
    assert standings[0].games_counted == 2


def test_differential_cap_applies_per_game_but_not_to_points_scored() -> None:
    standings = calculate_standings(
        make_entries((1, 2), {1: 0.1, 2: 0.2}),
        (
            MatchResult(
                1,
                1,
                2,
                (GameScore(21, 10), GameScore(11, 9)),
            ),
        ),
        diff_cap=7,
    )

    assert standings[0].point_differential == 9
    assert standings[0].points_scored == 32
    assert standings[0].games_counted == 2


def test_random_tiebreak_is_input_only_and_repeated_ranking_is_identical() -> None:
    matches = (
        match(1, 1, 2, 11, 10),
        match(2, 2, 3, 11, 10),
        match(3, 3, 1, 11, 10),
    )
    random_values = {1: 0.8, 2: 0.1, 3: 0.4}

    assert calculate_standings(
        make_entries((1, 2, 3), random_values), matches
    ) == calculate_standings(make_entries((1, 2, 3), random_values), matches)


def test_uneven_pool_seeding_uses_pool_position_then_rate_metrics_and_stored_draw() -> None:
    standings = [
        PoolStanding(1, 0, 1, 0.75, 4.0, 12.0, 0.9),
        PoolStanding(2, 1, 1, 1.0, 1.0, 11.0, 0.1),
        PoolStanding(3, 0, 2, 1.0, 9.0, 15.0, 0.1),
        PoolStanding(4, 1, 2, 1.0, 8.0, 20.0, 0.2),
        PoolStanding(5, 0, 1, 0.75, 4.0, 12.0, 0.2),
        PoolStanding(6, 0, 1, 0.75, 5.0, 10.0, 0.8),
        PoolStanding(7, 0, 1, 0.75, 4.0, 13.0, 0.9),
        PoolStanding(8, 1, 2, 1.0, 8.0, 22.0, 0.3),
    ]

    assert seed_across_pools(standings) == (2, 6, 7, 5, 1, 3, 8, 4)
