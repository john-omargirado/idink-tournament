from pydantic import BaseModel, Field, field_validator


class PinRequest(BaseModel):
    pin: str = Field(min_length=4, max_length=12, pattern=r"^[0-9]+$")


class RecoverRequest(PinRequest):
    recovery_code: str = Field(min_length=16, max_length=128)


class AuthStatusResponse(BaseModel):
    setup_complete: bool


class SetupResponse(BaseModel):
    recovery_code: str


class LoginResponse(BaseModel):
    session_token: str
    expires_at: str
