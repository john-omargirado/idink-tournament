import pytest

from backend.app.engine import PoolStanding, generate_bracket, seed_across_pools


@pytest.mark.parametrize("entry_count", [6, 10, 12])
def test_non_power_of_two_bracket_gives_byes_to_top_seeds(
    entry_count: int,
) -> None:
    matches = generate_bracket(tuple(range(1, entry_count + 1)))
    first_round = [match for match in matches if match.round_number == 1]
    expected_byes = (1 << (entry_count - 1).bit_length()) - entry_count

    assert sum(match.is_bye for match in first_round) == expected_byes
    assert sorted(
        match.winner_entry_id for match in first_round if match.is_bye
    ) == list(range(1, expected_byes + 1))


def test_bracket_seed_slots_cross_pool_positions_to_avoid_first_round_rematches() -> None:
    seeds = seed_across_pools(
        [
            _pool_seed(1, 0, 1),
            _pool_seed(2, 1, 1),
            _pool_seed(3, 0, 2),
            _pool_seed(4, 1, 2),
        ]
    )
    first_round = [
        match
        for match in generate_bracket(seeds)
        if match.round_number == 1
    ]

    assert seeds == (1, 2, 3, 4)
    assert {(match.entry_a_id, match.entry_b_id) for match in first_round} == {
        (1, 4),
        (2, 3),
    }


def test_different_pool_sizes_seed_into_a_valid_shared_bracket() -> None:
    pool_standings = [
        _pool_seed(1, 0, 1),
        _pool_seed(2, 1, 1),
        _pool_seed(3, 0, 2),
        _pool_seed(4, 1, 2),
        _pool_seed(5, 0, 3),
    ]

    bracket = generate_bracket(seed_across_pools(pool_standings))
    scheduled = [
        entry_id
        for match in bracket
        if match.round_number == 1 and match.stage == "knockout"
        for entry_id in (match.entry_a_id, match.entry_b_id)
        if entry_id is not None
    ]

    assert len(scheduled) == len(set(scheduled)) == 5


def test_optional_third_place_match_feeds_semifinal_losers() -> None:
    matches = generate_bracket((1, 2, 3, 4), third_place_match=True)
    third_place = next(match for match in matches if match.stage == "third_place")
    semifinals = [
        match
        for match in matches
        if match.round_number == 1 and match.stage == "knockout"
    ]

    assert len(semifinals) == 2
    assert third_place.source_a_match_id == semifinals[0].id
    assert third_place.source_a_kind == "loser"
    assert third_place.source_b_match_id == semifinals[1].id
    assert third_place.source_b_kind == "loser"


@pytest.mark.parametrize("entry_ids", [(), (1,), (1, 1, 2)])
def test_invalid_bracket_inputs_raise_value_error(
    entry_ids: tuple[int, ...],
) -> None:
    with pytest.raises(ValueError):
        generate_bracket(entry_ids)


def _pool_seed(entry_id: int, pool_index: int, position: int) -> PoolStanding:
    return PoolStanding(
        entry_id=entry_id,
        pool_index=pool_index,
        position=position,
        win_percentage=0.5,
        average_point_differential_per_game=0.0,
        average_points_per_game=10.0,
        random_tiebreak=entry_id / 10,
    )
