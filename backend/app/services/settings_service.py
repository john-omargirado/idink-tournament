from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.setting import Setting
from backend.app.services.audit_service import record_audit

DEFAULT_SETTINGS = {
    "lan_access_enabled": "true",
    "venue_name": "IDink",
    "default_rest_minutes": "10",
    "default_match_minutes": "20",
    "default_changeover_minutes": "3",
}


def get_settings(session: Session) -> dict[str, str]:
    stored = {
        row.key: row.value for row in session.scalars(select(Setting)).all()
    }
    return {**DEFAULT_SETTINGS, **stored}


def update_settings(session: Session, updates: dict[str, str]) -> dict[str, str]:
    current = get_settings(session)
    before = {key: current[key] for key in updates}
    for key, value in updates.items():
        setting = session.get(Setting, key)
        if setting is None:
            session.add(Setting(key=key, value=value))
        else:
            setting.value = value
    record_audit(
        session,
        action="settings_updated",
        entity_type="setting",
        entity_id=None,
        before=before,
        after=updates,
    )
    session.commit()
    return get_settings(session)
