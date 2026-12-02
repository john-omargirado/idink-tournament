from collections.abc import Generator

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.app.services.auth_service import validate_session_token

bearer_scheme = HTTPBearer(auto_error=False)


def get_session(request: Request) -> Generator[Session, None, None]:
    session_factory = getattr(request.app.state, "session_factory", None)
    if session_factory is None:
        raise HTTPException(status_code=503, detail="The database is not ready.")
    with session_factory() as session:
        yield session


def require_organizer(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: Session = Depends(get_session),
) -> str:
    if credentials is None or not validate_session_token(
        session, credentials.credentials
    ):
        raise HTTPException(status_code=401, detail="Organizer login is required.")
    return credentials.credentials
