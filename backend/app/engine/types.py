from dataclasses import dataclass
from typing import Literal


TournamentFormat = Literal["round_robin", "pools_knockout"]
EntryStatus = Literal["active", "withdrawn", "disqualified"]
MatchStatus = Literal["pending", "ready", "in_progress", "completed", "forfeited"]
FeedKind = Literal["winner", "loser"]


@dataclass(frozen=True, slots=True)
class Entry:
    id: int
    random_tiebreak: float
    status: EntryStatus = "active"


@dataclass(frozen=True, slots=True)
class FormatSuggestion:
    entry_count: int
    can_run: bool
    format: TournamentFormat | None


@dataclass(frozen=True, slots=True)
class DrawStep:
    step: int
    entry_id: int
    pool_index: int


@dataclass(frozen=True, slots=True)
class DrawSequence:
    seed: int | str
    pool_count: int
    pool_sizes: tuple[int, ...]
    steps: tuple[DrawStep, ...]


@dataclass(frozen=True, slots=True)
class GameScore:
    score_a: int
    score_b: int
    is_forfeit: bool = False


@dataclass(frozen=True, slots=True)
class MatchResult:
    match_id: int
    entry_a_id: int
    entry_b_id: int
    games: tuple[GameScore, ...]
    status: MatchStatus = "completed"
    forfeit_by_entry_id: int | None = None

    @property
    def winner_entry_id(self) -> int | None:
        if self.status not in {"completed", "forfeited"}:
            return None
        if self.forfeit_by_entry_id == self.entry_a_id:
            return self.entry_b_id
        if self.forfeit_by_entry_id == self.entry_b_id:
            return self.entry_a_id
        if self.forfeit_by_entry_id is not None:
            raise ValueError("Forfeiting entry must be one of the match entries.")
        wins = {self.entry_a_id: 0, self.entry_b_id: 0}
        for game in self.games:
            if game.score_a == game.score_b:
                continue
            winner_id = (
                self.entry_a_id
                if game.score_a > game.score_b
                else self.entry_b_id
            )
            wins[winner_id] += 1
        if wins[self.entry_a_id] == wins[self.entry_b_id]:
            return None
        return max(wins, key=wins.__getitem__)

    @property
    def loser_entry_id(self) -> int | None:
        winner_id = self.winner_entry_id
        if winner_id is None:
            return None
        return self.entry_b_id if winner_id == self.entry_a_id else self.entry_a_id


@dataclass(frozen=True, slots=True)
class Standing:
    entry_id: int
    wins: int
    losses: int
    win_percentage: float
    point_differential: int
    points_scored: int
    games_counted: int
    tiebreak_reason: str


@dataclass(frozen=True, slots=True)
class PoolStanding:
    entry_id: int
    pool_index: int
    position: int
    win_percentage: float
    average_point_differential_per_game: float
    average_points_per_game: float
    random_tiebreak: float


@dataclass(frozen=True, slots=True)
class ScoringRule:
    points_to_win: int
    win_by: int
    best_of: Literal[1, 3]


@dataclass(frozen=True, slots=True)
class RoundRule:
    stage: str
    rule: ScoringRule
    round_number: int | None = None
    is_final: bool = False


@dataclass(frozen=True, slots=True)
class BracketMatch:
    id: int
    round_number: int
    position: int
    stage: str
    entry_a_id: int | None = None
    entry_b_id: int | None = None
    source_a_match_id: int | None = None
    source_a_kind: FeedKind | None = None
    source_b_match_id: int | None = None
    source_b_kind: FeedKind | None = None
    is_bye: bool = False
    winner_entry_id: int | None = None
    loser_entry_id: int | None = None


@dataclass(frozen=True, slots=True)
class RecomputeResult:
    matches: tuple[BracketMatch, ...]
    affected_match_ids: tuple[int, ...]
