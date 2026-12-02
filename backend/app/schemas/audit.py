from pydantic import BaseModel


class AuditLogResponse(BaseModel):
    id: int
    occurred_at: str
    action: str
    entity_type: str | None
    entity_id: int | None
    tournament_id: int | None
    before_json: str | None
    after_json: str | None
    note: str | None
