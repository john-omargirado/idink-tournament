from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.api.dependencies import (
    get_event_publisher,
    get_session,
    require_organizer,
)
from backend.app.api.errors import ApiError
from backend.app.schemas.tournament import SystemSettingsUpdate
from backend.app.services.settings_service import get_settings, update_settings
from backend.app.services.event_publisher import EventPublisher

router = APIRouter(
    prefix="/api/system",
    tags=["system"],
    dependencies=[Depends(require_organizer)],
)


def _settings_response(values: dict[str, str]) -> dict[str, str | int | bool]:
    return {
        "lan_access_enabled": values["lan_access_enabled"].lower() == "true",
        "venue_name": values["venue_name"],
        "default_rest_minutes": int(values["default_rest_minutes"]),
        "default_match_minutes": int(values["default_match_minutes"]),
        "default_changeover_minutes": int(values["default_changeover_minutes"]),
    }


@router.get("/settings")
def read_settings(session: Session = Depends(get_session)) -> dict[str, str | int | bool]:
    return _settings_response(get_settings(session))


@router.put("/settings")
def write_settings(
    payload: SystemSettingsUpdate,
    session: Session = Depends(get_session),
    publisher: EventPublisher = Depends(get_event_publisher),
) -> dict[str, str | int | bool]:
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        return _settings_response(get_settings(session))
    if any(value is None for value in updates.values()):
        raise ApiError(422, "invalid_setting", "Setting values cannot be null.")
    formatted = {key: str(value).lower() if isinstance(value, bool) else str(value)
                 for key, value in updates.items()}
    if "venue_name" in formatted:
        formatted["venue_name"] = formatted["venue_name"].strip()
        if not formatted["venue_name"]:
            raise ApiError(422, "invalid_venue_name", "Venue name cannot be blank.")
    result = _settings_response(update_settings(session, formatted))
    publisher.publish("tournament_updated", {"settings": sorted(updates)})
    return result
