import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.errors import ApiError
from backend.app.models.audit_log import AuditLog
from backend.app.models.tournament import Tournament
from backend.app.schemas.audit import AuditLogResponse


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def record_audit(
    session: Session,
    *,
    action: str,
    entity_type: str | None,
    entity_id: int | None,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
    tournament_id: int | None = None,
    note: str | None = None,
) -> None:
    session.add(
        AuditLog(
            occurred_at=utc_now(),
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            tournament_id=tournament_id,
            before_json=json.dumps(before, sort_keys=True) if before is not None else None,
            after_json=json.dumps(after, sort_keys=True) if after is not None else None,
            note=note,
        )
    )


def list_audit(
    session: Session,
    tournament_id: int,
    *,
    entity_type: str | None,
    entity_id: int | None,
    page: int,
) -> list[AuditLogResponse]:
    if session.get(Tournament, tournament_id) is None:
        raise ApiError(404, "tournament_not_found", "Tournament was not found.")
    if page < 1:
        raise ApiError(422, "invalid_page", "Page must be a positive number.")
    statement = select(AuditLog).where(AuditLog.tournament_id == tournament_id)
    if entity_type is not None:
        statement = statement.where(AuditLog.entity_type == entity_type)
    if entity_id is not None:
        statement = statement.where(AuditLog.entity_id == entity_id)
    rows = session.scalars(
        statement.order_by(AuditLog.id.desc()).offset((page - 1) * 50).limit(50)
    ).all()
    return [
        AuditLogResponse(
            id=row.id,
            occurred_at=row.occurred_at,
            action=row.action,
            entity_type=row.entity_type,
            entity_id=row.entity_id,
            tournament_id=row.tournament_id,
            before_json=row.before_json,
            after_json=row.after_json,
            note=row.note,
        )
        for row in rows
    ]
