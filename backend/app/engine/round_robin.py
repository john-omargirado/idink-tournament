from itertools import combinations
from typing import Sequence


def generate_round_robin(entry_ids: Sequence[int]) -> tuple[tuple[int, int], ...]:
    if len(entry_ids) < 2:
        raise ValueError("A round robin requires at least two entries.")
    if len(set(entry_ids)) != len(entry_ids):
        raise ValueError("Entry IDs must be unique.")
    return tuple(combinations(entry_ids, 2))
