from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from backend.app.schemas.matches import MatchResponse
from backend.app.schemas.tournament import CourtResponse

CourtState = Literal[
    "unavailable",
    "available",
    "changeover",
    "assigned",
    "in_progress",
]


class QueueAssignmentInput(BaseModel):
    court_id: int | None = Field(default=None, gt=0)


class CourtAssignmentInput(BaseModel):
    court_id: int = Field(gt=0)


class MatchStartInput(BaseModel):
    court_id: int = Field(gt=0)


class QueueItemResponse(BaseModel):
    match: MatchResponse
    division_name: str
    division_priority: int
    waiting_reason: Literal[
        "assigned",
        "court_busy",
        "player_busy",
        "player_resting",
    ] | None
    blocked_player_name: str | None
    available_at: datetime | None
    can_assign: bool


class ScheduleQueueResponse(BaseModel):
    tournament_id: int
    items: list[QueueItemResponse]


class CourtStatusResponse(CourtResponse):
    state: CourtState
    match: MatchResponse | None
    available_at: datetime | None


class ScheduleEstimateResponse(BaseModel):
    tournament_id: int
    remaining_matches: int
    available_courts: int
    estimated_finish_at: datetime | None
    closing_time: str | None
    exceeds_closing_time: bool
