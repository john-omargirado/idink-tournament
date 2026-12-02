from datetime import date, time
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class TournamentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    start_date: date | None = None
    end_date: date | None = None
    rest_minutes: int | None = Field(default=None, ge=0, le=240)
    match_minutes: int | None = Field(default=None, ge=1, le=240)
    changeover_minutes: int | None = Field(default=None, ge=0, le=60)
    closing_time: time | None = None

    @model_validator(mode="after")
    def validate_dates(self) -> "TournamentCreate":
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("End date must be on or after start date.")
        if not self.name.strip():
            raise ValueError("Tournament name cannot be blank.")
        self.name = self.name.strip()
        return self


class TournamentUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    start_date: date | None = None
    end_date: date | None = None
    rest_minutes: int | None = Field(default=None, ge=0, le=240)
    match_minutes: int | None = Field(default=None, ge=1, le=240)
    changeover_minutes: int | None = Field(default=None, ge=0, le=60)
    closing_time: time | None = None


class TournamentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    start_date: str | None
    end_date: str | None
    status: str
    is_active: bool
    rest_minutes: int
    match_minutes: int
    changeover_minutes: int
    closing_time: str | None
    created_at: str
    updated_at: str


class CourtItem(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    is_available: bool = True


class CourtResponse(CourtItem):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tournament_id: int
    sort_order: int


class CourtListReplace(BaseModel):
    courts: list[CourtItem] = Field(min_length=1, max_length=12)


class CourtUpdate(BaseModel):
    is_available: bool


class DivisionFields(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    gender_group: str = Field(pattern=r"^(men|women|mixed)$")
    skill_level: str = Field(min_length=1, max_length=64)
    age_min: int | None = Field(default=None, ge=1, le=120)
    age_max: int | None = Field(default=None, ge=1, le=120)
    format: str = Field(pattern=r"^(round_robin|pools_knockout)$")
    priority: int = Field(ge=1, le=1000)
    advance_per_pool: int = Field(default=2, ge=1, le=16)
    third_place_match: bool = False
    points_to_win: int = Field(default=11, ge=1, le=99)
    win_by: int = Field(default=2, ge=0, le=20)
    best_of: Literal[1, 3] = 1
    diff_cap: int | None = Field(default=None, ge=1, le=99)
    forfeit_score_winner: int = Field(default=11, ge=1, le=99)
    forfeit_score_loser: int = Field(default=0, ge=0, le=99)

    @model_validator(mode="after")
    def validate_age_range(self) -> "DivisionFields":
        if self.age_min and self.age_max and self.age_max < self.age_min:
            raise ValueError("Maximum age must be on or above minimum age.")
        self.name = self.name.strip()
        if not self.name:
            raise ValueError("Division name cannot be blank.")
        return self


class DivisionCreate(DivisionFields):
    pass


class DivisionUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    gender_group: str | None = Field(default=None, pattern=r"^(men|women|mixed)$")
    skill_level: str | None = Field(default=None, min_length=1, max_length=64)
    age_min: int | None = Field(default=None, ge=1, le=120)
    age_max: int | None = Field(default=None, ge=1, le=120)
    format: str | None = Field(default=None, pattern=r"^(round_robin|pools_knockout)$")
    priority: int | None = Field(default=None, ge=1, le=1000)
    advance_per_pool: int | None = Field(default=None, ge=1, le=16)
    third_place_match: bool | None = None
    points_to_win: int | None = Field(default=None, ge=1, le=99)
    win_by: int | None = Field(default=None, ge=0, le=20)
    best_of: Literal[1, 3] | None = None
    diff_cap: int | None = Field(default=None, ge=1, le=99)
    forfeit_score_winner: int | None = Field(default=None, ge=1, le=99)
    forfeit_score_loser: int | None = Field(default=None, ge=0, le=99)


class DivisionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tournament_id: int
    name: str
    gender_group: str
    skill_level: str
    age_min: int | None
    age_max: int | None
    format: str
    status: str
    priority: int
    advance_per_pool: int
    third_place_match: bool
    points_to_win: int
    win_by: int
    best_of: int
    diff_cap: int | None
    forfeit_score_winner: int
    forfeit_score_loser: int
    created_at: str
    updated_at: str


class FormatSuggestion(BaseModel):
    entry_count: int
    can_run: bool
    format: str | None
    message: str


class RoundRuleFields(BaseModel):
    stage: str = Field(pattern=r"^(pool|knockout|third_place)$")
    round_number: int | None = Field(default=None, ge=1, le=20)
    is_final: bool = False
    points_to_win: int = Field(ge=1, le=99)
    win_by: int = Field(ge=0, le=20)
    best_of: Literal[1, 3]


class RoundRuleUpdate(BaseModel):
    rules: list[RoundRuleFields] = Field(max_length=100)


class RoundRuleReplace(BaseModel):
    rules: list[RoundRuleFields] = Field(max_length=100)

    @model_validator(mode="after")
    def require_unique_rules(self) -> "RoundRuleReplace":
        keys = [
            (rule.stage, rule.round_number, rule.is_final)
            for rule in self.rules
        ]
        if len(set(keys)) != len(keys):
            raise ValueError("Round rule combinations must be unique.")
        return self


class RoundRuleResponse(RoundRuleFields):
    model_config = ConfigDict(from_attributes=True)

    id: int
    division_id: int


class SystemSettingsUpdate(BaseModel):
    lan_access_enabled: bool | None = None
    venue_name: str | None = Field(default=None, max_length=120)
    default_rest_minutes: int | None = Field(default=None, ge=0, le=240)
    default_match_minutes: int | None = Field(default=None, ge=1, le=240)
    default_changeover_minutes: int | None = Field(default=None, ge=0, le=60)
