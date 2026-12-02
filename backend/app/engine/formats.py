from math import ceil

from backend.app.engine.types import FormatSuggestion


def suggest_format(entry_count: int) -> FormatSuggestion:
    _validate_entry_count(entry_count)
    if entry_count < 2:
        return FormatSuggestion(entry_count, False, None)
    if entry_count <= 5:
        return FormatSuggestion(entry_count, True, "round_robin")
    return FormatSuggestion(entry_count, True, "pools_knockout")


def default_pool_count(entry_count: int) -> int:
    _validate_entry_count(entry_count)
    if entry_count < 6:
        return 0
    return max(3, ceil(entry_count / 4))


def _validate_entry_count(entry_count: int) -> None:
    if entry_count < 0:
        raise ValueError("Entry count cannot be negative.")
