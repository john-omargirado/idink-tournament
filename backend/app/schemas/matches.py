from pydantic import BaseModel, Field


class GameScoreInput(BaseModel):
    a: int = Field(ge=0, le=99)
    b: int = Field(ge=0, le=99)


class ScoreInput(BaseModel):
    games: list[GameScoreInput] = Field(min_length=1, max_length=3)


class ScoreEditInput(ScoreInput):
    confirm_recompute: bool = False


class ForfeitInput(BaseModel):
    forfeit_by_entry_id: int = Field(gt=0)


class WithdrawalInput(BaseModel):
    confirm: bool = False


class RetireInput(BaseModel):
    retiring_entry_id: int = Field(gt=0)
    games: list[GameScoreInput] = Field(default_factory=list, max_length=2)


class MatchGameResponse(BaseModel):
    game_number: int
    a: int
    b: int
    is_forfeit: bool


class MatchResponse(BaseModel):
    id: int
    division_id: int
    stage: str
    pool_id: int | None
    round_number: int
    position: int
    entry_a_id: int | None
    entry_a_name: str | None
    entry_b_id: int | None
    entry_b_name: str | None
    source_a_match_id: int | None
    source_a_kind: str | None
    source_b_match_id: int | None
    source_b_kind: str | None
    is_bye: bool
    status: str
    court_id: int | None
    ready_at: str | None
    started_at: str | None
    completed_at: str | None
    winner_entry_id: int | None
    forfeit_by_entry_id: int | None
    games: list[MatchGameResponse]


class PoolEntryResponse(BaseModel):
    id: int
    display_name: str


class PoolResponse(BaseModel):
    id: int
    division_id: int
    name: str
    sort_order: int
    entries: list[PoolEntryResponse]


class StandingResponse(BaseModel):
    entry_id: int
    display_name: str
    pool_id: int | None
    pool_name: str | None
    position: int
    wins: int
    losses: int
    win_percentage: float
    point_differential: int
    points_scored: int
    games_counted: int
    tiebreak_reason: str


class EditPreviewResponse(BaseModel):
    match_id: int
    affected_matches: list[MatchResponse]
