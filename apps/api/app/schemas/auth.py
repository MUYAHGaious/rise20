"""Registration, verification, sign-in, password recovery and sessions (PRD §11)."""

import uuid
from datetime import datetime

from pydantic import Field

from app.schemas.common import (
    CountryCode,
    DisplayName,
    Email,
    Password,
    PhoneNumber,
    RequestModel,
    ResponseModel,
    Token,
    Username,
)
from app.schemas.profile import Me


class RegisterRequest(RequestModel):
    display_name: DisplayName
    username: Username
    email: Email
    phone: PhoneNumber = Field(description="Required. One account per phone number.")
    country: CountryCode
    password: Password
    invitation_token: Token | None = Field(
        default=None,
        description="Required while sign-up is invitation-only (the default). Used up when this form is submitted.",
    )


class VerifyEmailRequest(RequestModel):
    token: Token


class EmailOnlyRequest(RequestModel):
    email: Email


class LoginRequest(RequestModel):
    identifier: str = Field(min_length=3, max_length=254, description="Email or username.")
    password: str = Field(min_length=1, max_length=128)


class OtpRequest(RequestModel):
    """Request a one-time login code sent to the member's email."""

    email: Email


class OtpVerifyRequest(RequestModel):
    """Verify a one-time login code to sign in without a password."""

    email: Email
    code: str = Field(min_length=6, max_length=6, description="Six-digit code from the email.")


class ResetPasswordRequest(RequestModel):
    token: Token
    new_password: Password


class ChangePasswordRequest(RequestModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: Password


class SignedIn(ResponseModel):
    """Returned by sign-in. The session itself travels only in an HttpOnly cookie."""

    user: Me


class SessionItem(ResponseModel):
    id: uuid.UUID
    created_at: datetime
    last_seen_at: datetime
    expires_at: datetime
    device: str | None = Field(description="Short description derived from the user agent.")
    approximate_location: str | None = Field(
        description="Network hint only, for example the first part of the IP address."
    )
    current: bool


class SessionList(ResponseModel):
    items: list[SessionItem]
