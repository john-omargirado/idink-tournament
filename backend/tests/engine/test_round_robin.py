import pytest

from backend.app.engine import generate_round_robin


@pytest.mark.parametrize("entry_count", range(2, 6))
def test_round_robin_schedules_each_pair_once(entry_count: int) -> None:
    entry_ids = tuple(range(1, entry_count + 1))

    matches = generate_round_robin(entry_ids)

    assert len(matches) == entry_count * (entry_count - 1) // 2
    assert len(set(matches)) == len(matches)
    assert all(entry_a != entry_b for entry_a, entry_b in matches)


def test_three_entries_produce_exactly_three_matches() -> None:
    assert generate_round_robin((4, 5, 6)) == ((4, 5), (4, 6), (5, 6))


@pytest.mark.parametrize("entry_ids", [(), (1,), (1, 1)])
def test_invalid_round_robin_inputs_raise_value_error(
    entry_ids: tuple[int, ...],
) -> None:
    with pytest.raises(ValueError):
        generate_round_robin(entry_ids)
