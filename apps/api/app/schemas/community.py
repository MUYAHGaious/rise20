"""Invitations, announcements, the member directory, support and display labels."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import Field

from app.domain.vocab import SupportCategory, SupportStatus
from app.schemas.common import Email, Initials, LevelRef, RequestModel, ResponseModel

# ---------------------------------------------------------------- invitations (PRD §12)

type InvitationStatus = Literal["active", "used", "expired", "revoked"]


class InvitationCreated(ResponseModel):
    """The link is shown once, at creation; only its hash is stored."""

    id: uuid.UUID
    url: str = Field(examples=["https://rise20.example/join/3q2-…"])
    expires_at: datetime


class InvitationOut(ResponseModel):
    id: uuid.UUID
    status: InvitationStatus
    created_at: datetime
    expires_at: datetime
    used_at: datetime | None
    revoked_at: datetime | None


class InvitationPage(ResponseModel):
    items: list[InvitationOut]
    next_cursor: str | None


class InvitationCheck(ResponseModel):
    """Checking a link never uses it up."""

    valid: bool
    expires_at: datetime | None


# ---------------------------------------------------------------- announcements


class AnnouncementOut(ResponseModel):
    id: uuid.UUID
    title: str
    body: str
    published_at: datetime


class AnnouncementPage(ResponseModel):
    items: list[AnnouncementOut]
    next_cursor: str | None


# ---------------------------------------------------------------- directory


class DirectoryEntry(ResponseModel):
    """Only members who opted in to the directory appear (PRD §5)."""

    member_id: uuid.UUID
    display_name: str
    initials: Initials
    avatar_url: str | None = None
    level: LevelRef | None
    country: str | None


class DirectoryPage(ResponseModel):
    items: list[DirectoryEntry]
    next_cursor: str | None


class DirectoryQuery(RequestModel):
    q: str | None = Field(default=None, min_length=2, max_length=60)
    cursor: str | None = Field(default=None, max_length=200)
    limit: int = Field(default=20, ge=1, le=100)


# ---------------------------------------------------------------- support


class SupportRequestCreate(RequestModel):
    category: SupportCategory
    subject: str = Field(min_length=3, max_length=120)
    body: str = Field(min_length=10, max_length=4000)
    contact_email: Email | None = Field(
        default=None, description="Required when not signed in; ignored when signed in."
    )


class SupportRequestOut(ResponseModel):
    id: uuid.UUID
    category: SupportCategory
    subject: str
    status: SupportStatus
    created_at: datetime
    resolution_note: str | None


class SupportRequestList(ResponseModel):
    items: list[SupportRequestOut]


# ---------------------------------------------------------------- labels


class Labels(ResponseModel):
    """Configurable display labels (PRD §16 Configuration)."""

    roles: dict[str, str]
    levels: dict[str, str]
    seat_statuses: dict[str, str]
