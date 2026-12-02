from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.dependencies import get_session, require_organizer
from backend.app.models.skill_level import SkillLevel
from backend.app.schemas.player import SkillLevelReplace, SkillLevelResponse
from backend.app.services.player_service import replace_skill_levels

router = APIRouter(
    prefix="/api/skill-levels",
    tags=["skill-levels"],
    dependencies=[Depends(require_organizer)],
)


@router.get("", response_model=list[SkillLevelResponse])
def list_skill_levels(session: Session = Depends(get_session)) -> list[SkillLevel]:
    return list(
        session.scalars(select(SkillLevel).order_by(SkillLevel.sort_order)).all()
    )


@router.put("", response_model=list[SkillLevelResponse])
def replace_levels(
    payload: SkillLevelReplace,
    session: Session = Depends(get_session),
) -> list[SkillLevel]:
    return replace_skill_levels(
        session,
        [(level.key, level.label) for level in payload.levels],
    )
