from pydantic import BaseModel, ConfigDict, Field, field_validator


class PlayerFields(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    nickname: str | None = Field(default=None, max_length=100)
    gender: str = Field(pattern=r"^(male|female)$")
    skill_level: str = Field(min_length=1, max_length=64)
    phone: str | None = Field(default=None, max_length=64)
    birth_year: int | None = Field(default=None, ge=1900, le=2100)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("first_name", "last_name")
    @classmethod
    def require_nonblank_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Name fields cannot be blank.")
        return value

    @field_validator("nickname", "phone", "notes")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None


class PlayerCreate(PlayerFields):
    pass


class PlayerUpdate(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    nickname: str | None = Field(default=None, max_length=100)
    gender: str | None = Field(default=None, pattern=r"^(male|female)$")
    skill_level: str | None = Field(default=None, min_length=1, max_length=64)
    phone: str | None = Field(default=None, max_length=64)
    birth_year: int | None = Field(default=None, ge=1900, le=2100)
    notes: str | None = Field(default=None, max_length=2000)


class PlayerResponse(PlayerFields):
    model_config = ConfigDict(from_attributes=True)

    id: int
    is_anonymized: bool
    anonymized_at: str | None
    created_at: str
    updated_at: str


class PlayerPage(BaseModel):
    items: list[PlayerResponse]
    page: int
    page_size: int
    total: int


class SkillLevelResponse(BaseModel):
    key: str
    label: str
    sort_order: int


class SkillLevelItem(BaseModel):
    key: str = Field(min_length=1, max_length=64, pattern=r"^[a-z][a-z0-9_]*$")
    label: str = Field(min_length=1, max_length=80)

    @field_validator("label")
    @classmethod
    def require_nonblank_label(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Skill-level labels cannot be blank.")
        return value


class SkillLevelReplace(BaseModel):
    levels: list[SkillLevelItem] = Field(min_length=1, max_length=32)


class PlayerImportPreviewRow(BaseModel):
    row_number: int = Field(ge=2)
    first_name: str | None = None
    last_name: str | None = None
    nickname: str | None = None
    gender: str | None = None
    skill_level: str | None = None
    phone: str | None = None
    birth_year: int | None = None
    notes: str | None = None
    errors: list[str] = Field(default_factory=list)
    duplicate_player_id: int | None = None


class PlayerImportPreview(BaseModel):
    rows: list[PlayerImportPreviewRow]
    file_errors: list[str] = Field(default_factory=list)


class PlayerImportCommit(BaseModel):
    rows: list[PlayerFields] = Field(min_length=1, max_length=1000)


class PlayerImportResult(BaseModel):
    created: int
    players: list[PlayerResponse]
