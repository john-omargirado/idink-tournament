from collections import Counter

import pytest

from backend.app.engine import (
    Entry,
    balanced_pool_sizes,
    default_pool_count,
    draw_pools,
    eligible_entry_ids,
    suggest_format,
)


@pytest.mark.parametrize("entry_count", range(2, 17))
def test_suggest_format_for_supported_entry_counts(entry_count: int) -> None:
    suggestion = suggest_format(entry_count)

    assert suggestion.entry_count == entry_count
    assert suggestion.can_run is True
    assert suggestion.format == (
        "round_robin" if entry_count <= 5 else "pools_knockout"
    )


@pytest.mark.parametrize("entry_count", (0, 1))
def test_fewer_than_two_entries_cannot_run(entry_count: int) -> None:
    suggestion = suggest_format(entry_count)

    assert suggestion.can_run is False
    assert suggestion.format is None


@pytest.mark.parametrize("entry_count", range(2, 17))
def test_default_pool_count_targets_four_pairs_with_minimum_three(
    entry_count: int,
) -> None:
    expected = 0 if entry_count < 6 else max(3, (entry_count + 3) // 4)

    assert default_pool_count(entry_count) == expected


@pytest.mark.parametrize("entry_count", range(2, 17))
def test_pool_sizes_are_balanced_and_larger_pools_come_first(
    entry_count: int,
) -> None:
    for pool_count in range(1, min(4, entry_count) + 1):
        sizes = balanced_pool_sizes(entry_count, pool_count)

        assert sum(sizes) == entry_count
        assert max(sizes) - min(sizes) <= 1
        assert sizes == tuple(sorted(sizes, reverse=True))


def test_draw_is_reproducible_balanced_and_contains_each_entry_once() -> None:
    entry_ids = tuple(range(1, 13))

    first = draw_pools(entry_ids, pool_count=3, seed=4815)
    second = draw_pools(entry_ids, pool_count=3, seed=4815)

    assert first == second
    assert first.pool_sizes == (4, 4, 4)
    assert sorted(step.entry_id for step in first.steps) == list(entry_ids)
    assert Counter(step.pool_index for step in first.steps) == {
        0: 4,
        1: 4,
        2: 4,
    }


def test_draw_accepts_a_pool_count_override_and_handles_uneven_sizes() -> None:
    draw = draw_pools(tuple(range(1, 8)), pool_count=2, seed="fixed")

    assert draw.pool_sizes == (4, 3)
    assert Counter(step.pool_index for step in draw.steps) == {0: 4, 1: 3}


def test_draw_has_roughly_uniform_balanced_splits_for_fixed_seed_range() -> None:
    seeds = range(9_000)
    splits: Counter[tuple[tuple[int, ...], ...]] = Counter()
    for seed in seeds:
        draw = draw_pools(tuple(range(1, 7)), pool_count=3, seed=seed)
        pools = tuple(
            tuple(
                sorted(
                    step.entry_id
                    for step in draw.steps
                    if step.pool_index == pool_index
                )
            )
            for pool_index in range(3)
        )
        splits[pools] += 1

    expected_frequency = len(seeds) / 90
    tolerance = 0.30
    assert len(splits) == 90
    assert all(
        expected_frequency * (1 - tolerance)
        <= count
        <= expected_frequency * (1 + tolerance)
        for count in splits.values()
    )


def test_withdrawn_entries_are_excluded_before_the_draw() -> None:
    entries = [
        Entry(id=1, random_tiebreak=0.1),
        Entry(id=2, random_tiebreak=0.2, status="withdrawn"),
        Entry(id=3, random_tiebreak=0.3),
    ]

    assert eligible_entry_ids(entries) == (1, 3)


@pytest.mark.parametrize(
    ("entry_ids", "pool_count"),
    [
        ((1, 2, 3, 4, 5), 2),
        ((1, 2, 3, 4, 5, 6), 1),
        ((1, 2, 3, 4, 5, 6), 5),
        ((1, 2, 3, 4, 5, 6, 6), 2),
    ],
)
def test_invalid_draw_inputs_raise_value_error(
    entry_ids: tuple[int, ...],
    pool_count: int,
) -> None:
    with pytest.raises(ValueError):
        draw_pools(entry_ids, pool_count, seed=3)
