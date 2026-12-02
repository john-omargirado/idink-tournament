import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from backend.app.models.audit_log import AuditLog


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
