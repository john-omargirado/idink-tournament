from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.api.dependencies import get_session, require_organizer
from backend.app.schemas.audit import AuditLogResponse
from backend.app.services import audit_service

router = APIRouter(
    tags=["audit"],
    dependencies=[Depends(require_organizer)],
)


@router.get(
    "/api/tournaments/{tournament_id}/audit",
    response_model=list[AuditLogResponse],
)
def audit_list(
    tournament_id: int,
    entity_type: str | None = None,
    entity_id: int | None = None,
    page: int = Query(default=1, ge=1),
    session: Session = Depends(get_session),
) -> list[AuditLogResponse]:
    return audit_service.list_audit(
        session,
        tournament_id,
        entity_type=entity_type,
        entity_id=entity_id,
        page=page,
    )
