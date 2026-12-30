"""The signed-in member's own profile, privacy, preferences and account closure."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import Field

from app.domain.vocab import (
    AccountStatus,
    ClosureStatus,
    Locale,
    PrivacyField,
    StaffRole,
    Visibility,
)
from app.schemas.common import (
    CountryCode,
    DisplayName,
    Initials,
    LevelRef,
    MemberRef,
    PhoneNumber,
    RequestModel,
    ResponseModel,
)


class Me(ResponseModel):
    """Everything about the signed-in member, for the member themselves only."""

    id: uuid.UUID
    username: str
    display_name: str
    initials: Initials
    avatar_url: str | None = None
    email: str
    email_verified: bool
    country: str
    phone: str | None
    whatsapp: str | None
    role: StaffRole
    account_status: AccountStatus
    level: LevelRef | None
    upline: MemberRef | None = Field(
        default=None, description="The member who invited this one (brief §3)."
    )
    downline_confirmed: int = Field(
        description="How many members this one invited have a confirmed seat (brief §4)."
    )
    auto_join_next_board: bool = Field(
        default=False,
        description="When true, automatically joins the next board once 4 Sparks gift this member.",
    )
    locale: Locale


class UpdateProfileRequest(RequestModel):
    """Only the fields sent are changed. Send null for phone or WhatsApp to remove it."""

    display_name: DisplayName | None = None
    country: CountryCode | None = None
    phone: PhoneNumber | None = None
    whatsapp: PhoneNumber | None = None
    locale: Locale | None = None
    auto_join_next_board: bool | None = None


class AvatarUploadRequest(RequestModel):
    """Base64-encoded profile image (JPEG, PNG, or WebP, max 512 KB decoded)."""

    content_type: Literal["image/jpeg", "image/png", "image/webp"]
    data_base64: str = Field(min_length=4, max_length=720_000)


class PrivacySettings(ResponseModel):
    """Who can see each field: `private` (only me), `group` (my board), `members` (all members)."""

    phone: Visibility
    whatsapp: Visibility
    email: Visibility
    country: Visibility
    directory_listed: bool


class UpdatePrivacyRequest(RequestModel):
    phone: Visibility | None = None
    whatsapp: Visibility | None = None
    email: Visibility | None = None
    country: Visibility | None = None
    directory_listed: bool | None = None


class ConsentHistoryItem(ResponseModel):
    field: PrivacyField
    old_value: str
    new_value: str
    created_at: datetime


class ConsentHistory(ResponseModel):
    items: list[ConsentHistoryItem]


class ClosureRequestCreate(RequestModel):
    reason: str | None = Field(default=None, max_length=1000)


class ClosureRequestOut(ResponseModel):
    id: uuid.UUID
    status: ClosureStatus
    created_at: datetime


class NotificationPreference(ResponseModel):
    event_type: str
    email_enabled: bool
    can_disable: bool = Field(description="False for security notices, which always send.")


class NotificationPreferences(ResponseModel):
    items: list[NotificationPreference]


class NotificationPreferenceChange(RequestModel):
    event_type: str = Field(max_length=40)
    email_enabled: bool


class UpdateNotificationPreferences(RequestModel):
    items: list[NotificationPreferenceChange] = Field(min_length=1, max_length=50)
