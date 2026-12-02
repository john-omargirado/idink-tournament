from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.api.dependencies import get_session, require_organizer
from backend.app.schemas.auth import (
    AuthStatusResponse,
    LoginResponse,
    PinRequest,
    RecoverRequest,
    SetupResponse,
)
from backend.app.services.auth_service import (
    has_pin,
    login,
    logout,
    recover_pin,
    setup_pin,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.get("/status", response_model=AuthStatusResponse)
def auth_status(session: Session = Depends(get_session)) -> AuthStatusResponse:
    return AuthStatusResponse(setup_complete=has_pin(session))


@router.post("/setup", response_model=SetupResponse)
def auth_setup(
    payload: PinRequest,
    session: Session = Depends(get_session),
) -> SetupResponse:
    try:
        code = setup_pin(session, payload.pin)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return SetupResponse(recovery_code=code)


@router.post("/login", response_model=LoginResponse)
def auth_login(
    payload: PinRequest,
    session: Session = Depends(get_session),
) -> LoginResponse:
    result = login(session, payload.pin)
    if result is None:
        raise HTTPException(status_code=401, detail="The PIN is incorrect.")
    token, expires_at = result
    return LoginResponse(session_token=token, expires_at=expires_at)


@router.post("/logout", status_code=204)
def auth_logout(
    token: str = Depends(require_organizer),
    session: Session = Depends(get_session),
) -> None:
    logout(session, token)


@router.post("/recover", status_code=204)
def auth_recover(
    payload: RecoverRequest,
    session: Session = Depends(get_session),
) -> None:
    if not has_pin(session):
        raise HTTPException(status_code=409, detail="Organizer setup is not complete.")
    if not recover_pin(session, payload.recovery_code, payload.pin):
        raise HTTPException(status_code=401, detail="The recovery code is incorrect.")
