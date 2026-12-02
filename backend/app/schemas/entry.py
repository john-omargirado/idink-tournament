from pydantic import BaseModel, ConfigDict, Field, field_validator


class EntryCreate(BaseModel):
    player_ids: list[int] = Field(min_length=2, max_length=2)
    confirm: bool = False

    @field_validator("player_ids")
    @classmethod
    def require_two_distinct_players(cls, value: list[int]) -> list[int]:
        if value[0] == value[1]:
            raise ValueError("A pair must contain two different players.")
        return value


class EntryUpdate(BaseModel):
    paid: bool | None = None
    display_name: str | None = Field(default=None, min_length=1, max_length=180)


class EntryReplacePlayer(BaseModel):
    player_id: int = Field(gt=0)
    slot: int = Field(ge=1, le=2)


class EntryPlayerResponse(BaseModel):
    id: int
    first_name: str
    last_name: str
    nickname: str | None
    gender: str
    skill_level: str


class EntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    division_id: int
    display_name: str
    paid: bool
    status: str
    players: list[EntryPlayerResponse]
    created_at: str
    updated_at: str
