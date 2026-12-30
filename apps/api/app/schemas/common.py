"""Shared building blocks for request and response schemas."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints


def _no_links(value: str) -> str:
    lowered = value.lower()
    if "://" in lowered or "www." in lowered:
        raise ValueError("Names can't contain web addresses.")
    return value


DisplayName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=60,
        pattern=r"^[^\x00-\x1f\x7f<>]+$",
    ),
    AfterValidator(_no_links),
]
"""Printable text only: no line breaks, angle brackets or web addresses."""
Username = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_]{3,30}$")]
Email = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"),
]
Password = Annotated[str, StringConstraints(min_length=12, max_length=128)]
"""At least 12 characters, no composition rules; checked against a breached-password list."""
CountryCode = Annotated[str, StringConstraints(pattern=r"^[A-Z]{2}$")]
"""ISO 3166-1 alpha-2, for example CM."""
PhoneNumber = Annotated[str, StringConstraints(strip_whitespace=True, min_length=4, max_length=24)]
"""Accepted in local or international form; stored in E.164 (+237…)."""
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]
Token = Annotated[str, StringConstraints(min_length=20, max_length=200)]
Cursor = Annotated[str, StringConstraints(max_length=200)]
Initials = Annotated[str, StringConstraints(min_length=1, max_length=8)]


class RequestModel(BaseModel):
    """Base for request bodies: unknown fields are rejected, strings are trimmed."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ResponseModel(BaseModel):
    """Base for responses: only declared fields ever leave the server."""

    model_config = ConfigDict(extra="ignore", from_attributes=True)


class FieldError(ResponseModel):
    field: str
    message: str


class ErrorDetail(ResponseModel):
    code: str = Field(examples=["not_found", "validation_failed", "rate_limited", "forbidden"])
    message: str
    fields: list[FieldError] = Field(default_factory=list[FieldError])


class ErrorBody(ResponseModel):
    error: ErrorDetail


class Health(ResponseModel):
    status: Literal["ok"]


class Message(ResponseModel):
    """A plain acknowledgement. Used where the answer must not reveal whether an account exists."""

    message: str


class LevelRef(ResponseModel):
    code: str = Field(examples=["GENESIS"])
    display_name: str


class GroupRef(ResponseModel):
    id: uuid.UUID
    name: str
    level: LevelRef


class MemberRef(ResponseModel):
    """The minimum needed to show another member: no contact details."""

    member_id: uuid.UUID
    display_name: str
    initials: Initials
    avatar_url: str | None = None


class CursorQuery(RequestModel):
    cursor: Cursor | None = None
    limit: int = Field(default=20, ge=1, le=100)


class Timestamped(ResponseModel):
    created_at: datetime
