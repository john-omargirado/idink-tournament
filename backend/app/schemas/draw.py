from pydantic import BaseModel, Field


class DrawConfirm(BaseModel):
    confirm: bool


class DrawAdjust(BaseModel):
    pools: list[list[int]] = Field(min_length=2, max_length=4)


class DrawEntry(BaseModel):
    id: int
    display_name: str


class DrawStepResponse(BaseModel):
    step: int
    entry: DrawEntry
    pool_index: int
    pool_name: str
    open_pools: list[str]


class DrawPoolCard(BaseModel):
    pool_index: int
    name: str
    size: int
    entries: list[DrawEntry]


class DrawProgress(BaseModel):
    draft_id: int
    status: str
    pool_count: int
    pool_sizes: list[int]
    revealed_count: int
    remaining_count: int
    steps: list[DrawStepResponse]
    pools: list[DrawPoolCard]


class DivisionLockResponse(BaseModel):
    division_id: int
    status: str
    match_count: int
