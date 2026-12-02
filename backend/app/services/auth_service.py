import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.app_meta import AppMeta
from backend.app.services.audit_service import record_audit

PBKDF2_ITERATIONS = 310_000
SESSION_HOURS = 12


def has_pin(session: Session) -> bool:
    return _get_meta(session, "pin_hash") is not None


def setup_pin(session: Session, pin: str) -> str:
    if has_pin(session):
        raise ValueError("Organizer setup has already been completed.")
    recovery_code = secrets.token_urlsafe(24)
    _set_meta(session, "pin_hash", _hash_secret(pin))
    _set_meta(session, "recovery_code_hash", _hash_secret(recovery_code))
    record_audit(
        session,
        action="pin_setup",
        entity_type="auth",
        entity_id=None,
        before={"setup_complete": False},
        after={"setup_complete": True},
    )
    session.commit()
    return recovery_code


def login(session: Session, pin: str) -> tuple[str, str] | None:
    stored_hash = _get_meta(session, "pin_hash")
    if stored_hash is None or not _verify_secret(pin, stored_hash):
        return None

    previous_session = _get_meta(session, "session_token_hash")
    token = secrets.token_urlsafe(32)
    expires_at = (datetime.now(timezone.utc) + timedelta(hours=SESSION_HOURS)).isoformat(
        timespec="seconds"
    )
    _set_meta(session, "session_token_hash", hashlib.sha256(token.encode()).hexdigest())
    _set_meta(session, "session_expires_at", expires_at)
    record_audit(
        session,
        action="organizer_login",
        entity_type="auth",
        entity_id=None,
        before={"session_active": previous_session is not None},
        after={"session_active": True},
    )
    session.commit()
    return token, expires_at


def logout(session: Session, token: str) -> None:
    stored_hash = _get_meta(session, "session_token_hash")
    if stored_hash and hmac.compare_digest(
        stored_hash, hashlib.sha256(token.encode()).hexdigest()
    ):
        _delete_meta(session, "session_token_hash")
        _delete_meta(session, "session_expires_at")
        record_audit(
            session,
            action="organizer_logout",
            entity_type="auth",
            entity_id=None,
            before={"session_active": True},
            after={"session_active": False},
        )
        session.commit()


def recover_pin(session: Session, recovery_code: str, new_pin: str) -> bool:
    stored_hash = _get_meta(session, "recovery_code_hash")
    if stored_hash is None or not _verify_secret(recovery_code, stored_hash):
        return False

    _set_meta(session, "pin_hash", _hash_secret(new_pin))
    _delete_meta(session, "recovery_code_hash")
    _delete_meta(session, "session_token_hash")
    _delete_meta(session, "session_expires_at")
    record_audit(
        session,
        action="pin_reset",
        entity_type="auth",
        entity_id=None,
        before={"recovery_code_available": True},
        after={"recovery_code_available": False},
    )
    session.commit()
    return True


def validate_session_token(session: Session, token: str) -> bool:
    stored_hash = _get_meta(session, "session_token_hash")
    expires_at = _get_meta(session, "session_expires_at")
    if stored_hash is None or expires_at is None:
        return False
    try:
        expiry = datetime.fromisoformat(expires_at)
    except ValueError:
        return False
    if expiry <= datetime.now(timezone.utc):
        return False
    supplied_hash = hashlib.sha256(token.encode()).hexdigest()
    return hmac.compare_digest(stored_hash, supplied_hash)


def _hash_secret(secret: str) -> str:
    salt = secrets.token_bytes(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256", secret.encode("utf-8"), salt, PBKDF2_ITERATIONS
    )
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${derived.hex()}"


def _verify_secret(secret: str, encoded: str) -> bool:
    try:
        algorithm, iteration_text, salt_hex, expected_hex = encoded.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iteration_text)
        derived = hashlib.pbkdf2_hmac(
            "sha256",
            secret.encode("utf-8"),
            bytes.fromhex(salt_hex),
            iterations,
        )
        return hmac.compare_digest(derived.hex(), expected_hex)
    except (ValueError, TypeError):
        return False


def _get_meta(session: Session, key: str) -> str | None:
    row = session.get(AppMeta, key)
    return row.value if row else None


def _set_meta(session: Session, key: str, value: str) -> None:
    row = session.get(AppMeta, key)
    if row is None:
        session.add(AppMeta(key=key, value=value))
    else:
        row.value = value


def _delete_meta(session: Session, key: str) -> None:
    row = session.scalar(select(AppMeta).where(AppMeta.key == key))
    if row is not None:
        session.delete(row)
