from random import Random
from typing import Sequence

from backend.app.engine.types import DrawSequence, DrawStep, Entry


def eligible_entry_ids(entries: Sequence[Entry]) -> tuple[int, ...]:
    return tuple(entry.id for entry in entries if entry.status == "active")


def balanced_pool_sizes(entry_count: int, pool_count: int) -> tuple[int, ...]:
    if entry_count < 2:
        raise ValueError("At least two entries are required.")
    if pool_count < 1 or pool_count > entry_count:
        raise ValueError("Pool count must be between one and the entry count.")
    base_size, larger_pool_count = divmod(entry_count, pool_count)
    return tuple(
        base_size + (1 if index < larger_pool_count else 0)
        for index in range(pool_count)
    )


def draw_pools(
    entry_ids: Sequence[int],
    pool_count: int,
    seed: int | str,
) -> DrawSequence:
    if len(entry_ids) < 6:
        raise ValueError("Pool draws require at least six entries.")
    if len(set(entry_ids)) != len(entry_ids):
        raise ValueError("Entry IDs must be unique.")
    if pool_count < 2 or pool_count > 4:
        raise ValueError("Pool count must be between two and four.")
    sizes = balanced_pool_sizes(len(entry_ids), pool_count)
    rng = Random(seed)
    shuffled_entries = list(entry_ids)
    rng.shuffle(shuffled_entries)
    remaining = list(sizes)
    steps: list[DrawStep] = []
    for index, entry_id in enumerate(shuffled_entries, start=1):
        pool_index = rng.choices(
            range(pool_count),
            weights=remaining,
            k=1,
        )[0]
        remaining[pool_index] -= 1
        steps.append(DrawStep(index, entry_id, pool_index))
    return DrawSequence(seed, pool_count, sizes, tuple(steps))
