"""Database tables (PRD §17 plus the additions in the approved design)."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Computed,
    DateTime,
    FetchedValue,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import INET, JSONB
from sqlalchemy.orm import Mapped, MappedColumn, mapped_column

from app.db.base import Base, CreatedAt, Timestamp, UUIDPk, one_of
from app.domain import vocab

_USER_FK = "users.id"


def _user_fk(*, nullable: bool = False, cascade: bool = False) -> MappedColumn[Any]:
    return mapped_column(
        ForeignKey(_USER_FK, ondelete="CASCADE" if cascade else "RESTRICT"),
        nullable=nullable,
        index=True,
    )


# ---------------------------------------------------------------- accounts


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        one_of("account_status", vocab.ACCOUNT_STATUSES),
        one_of("role", vocab.STAFF_ROLES),
        one_of("locale", vocab.LOCALES),
        CheckConstraint("char_length(display_name) BETWEEN 1 AND 60", name="display_name_length"),
        CheckConstraint("username ~ '^[A-Za-z0-9_]{3,30}$'", name="username_format"),
        CheckConstraint("country ~ '^[A-Z]{2}$'", name="country_iso2"),
        Index("uq_users_username_lower", func.lower(text("username")), unique=True),
        Index("uq_users_email_lower", func.lower(text("email")), unique=True),
    )

    id: Mapped[UUIDPk]
    username: Mapped[str] = mapped_column(String(30))
    display_name: Mapped[str] = mapped_column(String(60))
    email: Mapped[str] = mapped_column(String(254))
    country: Mapped[str] = mapped_column(String(2))
    password_hash: Mapped[str] = mapped_column(Text)
    email_verified_at: Mapped[Timestamp | None]
    account_status: Mapped[str] = mapped_column(String(24), server_default="pending_verification")
    role: Mapped[str] = mapped_column(String(24), server_default="member")
    current_level_id: Mapped[int | None] = mapped_column(
        ForeignKey("community_level.id", ondelete="RESTRICT")
    )
    upline_user_id: Mapped[uuid.UUID | None] = _user_fk(nullable=True)
    """The member who invited this one (brief §3). Kept for life, across board moves."""
    locale: Mapped[str] = mapped_column(String(5), server_default="en")
    auto_join_next_board: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    system_owned_at: Mapped[Timestamp | None]
    avatar_updated_at: Mapped[Timestamp | None]
    created_at: Mapped[CreatedAt]
    updated_at: Mapped[CreatedAt]
    closed_at: Mapped[Timestamp | None]


class UserContact(Base):
    """Phone and WhatsApp numbers, encrypted by the application (AES-256-GCM)."""

    __tablename__ = "user_contact"
    __table_args__ = (
        Index(
            "uq_user_contact_phone_lookup",
            "phone_lookup",
            unique=True,
            postgresql_where=text("phone_lookup IS NOT NULL"),
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(_USER_FK, ondelete="CASCADE"), primary_key=True
    )
    phone_ciphertext: Mapped[bytes | None] = mapped_column(LargeBinary)
    phone_lookup: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    """Keyed hash of the phone number; unique, so one number belongs to one account."""
    whatsapp_ciphertext: Mapped[bytes | None] = mapped_column(LargeBinary)
    updated_at: Mapped[CreatedAt]


class UserAvatar(Base):
    """Member profile picture bytes (JPEG, PNG, or WebP, up to 512 KB)."""

    __tablename__ = "user_avatar"
    __table_args__ = (
        CheckConstraint(
            "content_type IN ('image/jpeg', 'image/png', 'image/webp')",
            name="content_type",
        ),
        CheckConstraint("octet_length(data) BETWEEN 1 AND 524288", name="size"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(_USER_FK, ondelete="CASCADE"), primary_key=True
    )
    content_type: Mapped[str] = mapped_column(String(32))
    data: Mapped[bytes] = mapped_column(LargeBinary)
    updated_at: Mapped[CreatedAt]


class ProfilePrivacy(Base):
    __tablename__ = "profile_privacy"
    __table_args__ = (
        one_of("phone_visibility", vocab.VISIBILITIES),
        one_of("whatsapp_visibility", vocab.VISIBILITIES),
        one_of("email_visibility", vocab.VISIBILITIES),
        one_of("country_visibility", vocab.VISIBILITIES),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(_USER_FK, ondelete="CASCADE"), primary_key=True
    )
    phone_visibility: Mapped[str] = mapped_column(String(10), server_default="private")
    whatsapp_visibility: Mapped[str] = mapped_column(String(10), server_default="private")
    email_visibility: Mapped[str] = mapped_column(String(10), server_default="private")
    country_visibility: Mapped[str] = mapped_column(String(10), server_default="private")
    directory_listed: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    updated_at: Mapped[CreatedAt]


class ConsentEvent(Base):
    """History of contact-sharing choices (PRD §19: consent and withdrawal)."""

    __tablename__ = "consent_event"
    __table_args__ = (one_of("field", vocab.PRIVACY_FIELDS),)

    id: Mapped[UUIDPk]
    user_id: Mapped[uuid.UUID] = _user_fk(cascade=True)
    field: Mapped[str] = mapped_column(String(12))
    old_value: Mapped[str] = mapped_column(String(10))
    new_value: Mapped[str] = mapped_column(String(10))
    created_at: Mapped[CreatedAt]


class SignupDevice(Base):
    """A random marker kept by each browser that created an account (one account per device).
    An administrator can release a marker to allow another account from that browser."""

    __tablename__ = "signup_device"

    device_hash: Mapped[bytes] = mapped_column(LargeBinary(32), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(_USER_FK, ondelete="CASCADE"), primary_key=True, index=True
    )
    created_at: Mapped[CreatedAt]
    released_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey(_USER_FK, ondelete="SET NULL"))
    released_at: Mapped[Timestamp | None]


class UserSession(Base):
    """Server-side sessions. Only a SHA-256 hash of the cookie token is stored."""

    __tablename__ = "user_session"

    id: Mapped[UUIDPk]
    user_id: Mapped[uuid.UUID] = _user_fk(cascade=True)
    token_hash: Mapped[bytes] = mapped_column(LargeBinary(32), unique=True)
    created_at: Mapped[CreatedAt]
    last_seen_at: Mapped[CreatedAt]
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[Timestamp | None]
    ip_address: Mapped[str | None] = mapped_column(INET)
    user_agent: Mapped[str | None] = mapped_column(String(300))
    device_hash: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    """Hash of the browser marker, to recognise devices the member has used before."""


class AuthToken(Base):
    """Email-verification and password-reset tokens (hashed, expiring)."""

    __tablename__ = "auth_token"
    __table_args__ = (one_of("purpose", vocab.TOKEN_PURPOSES),)

    id: Mapped[UUIDPk]
    user_id: Mapped[uuid.UUID] = _user_fk(cascade=True)
    purpose: Mapped[str] = mapped_column(String(24))
    token_hash: Mapped[bytes] = mapped_column(LargeBinary(32), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[Timestamp | None]
    created_at: Mapped[CreatedAt]


class OtpCode(Base):
    """One-time login codes (hashed, expiring)."""

    __tablename__ = "otp_code"

    id: Mapped[UUIDPk]
    user_id: Mapped[uuid.UUID] = _user_fk(cascade=True)
    code_hash: Mapped[bytes] = mapped_column(LargeBinary(32), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[Timestamp | None]
    created_at: Mapped[CreatedAt]


class RateLimit(Base):
    """Fixed-window counters for login, reset, invitation, chat and report limits."""

    __tablename__ = "rate_limit"

    key: Mapped[str] = mapped_column(String(200), primary_key=True)
    hits: Mapped[int] = mapped_column(Integer, server_default="0")
    window_started_at: Mapped[CreatedAt]
    blocked_until: Mapped[Timestamp | None]


# ---------------------------------------------------------------- community


class CommunityLevel(Base):
    __tablename__ = "community_level"

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    display_name: Mapped[str] = mapped_column(String(40))
    sort_order: Mapped[int] = mapped_column(SmallInteger, unique=True)
    active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))


class CommunityGroup(Base):
    __tablename__ = "community_group"
    __table_args__ = (one_of("status", vocab.GROUP_STATUSES),)

    id: Mapped[UUIDPk]
    level_id: Mapped[int] = mapped_column(
        ForeignKey("community_level.id", ondelete="RESTRICT"), index=True
    )
    name: Mapped[str] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(10), server_default="active")
    left_split_at: Mapped[Timestamp | None]
    right_split_at: Mapped[Timestamp | None]
    left_split_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    right_split_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[CreatedAt]
    created_by: Mapped[uuid.UUID | None] = _user_fk(nullable=True)


_ROLE_EXPR = (
    "CASE WHEN seat_index = 1 THEN 'legend' WHEN seat_index <= 3 THEN 'guide' "
    "WHEN seat_index <= 7 THEN 'builder' ELSE 'spark' END"
)
_BRANCH_EXPR = (
    "CASE WHEN seat_index = 1 THEN 'centre' "
    "WHEN seat_index IN (2, 4, 5, 8, 9, 10, 11) THEN 'left' ELSE 'right' END"
)


class GroupPosition(Base):
    """One row per seat (15 per group). Role and branch follow from the seat index."""

    __tablename__ = "group_position"
    __table_args__ = (
        UniqueConstraint("group_id", "seat_index", name="uq_group_position_seat"),
        CheckConstraint("seat_index BETWEEN 1 AND 15", name="seat_index_range"),
        one_of("status", vocab.SEAT_STATUSES),
        CheckConstraint("(user_id IS NULL) = (status = 'open')", name="occupant_matches_status"),
        Index(
            "uq_group_position_one_seat_per_board",
            "group_id",
            "user_id",
            unique=True,
            postgresql_where=text("user_id IS NOT NULL"),
        ),
    )

    id: Mapped[UUIDPk]
    group_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("community_group.id", ondelete="CASCADE"), index=True
    )
    seat_index: Mapped[int] = mapped_column(SmallInteger)
    role_code: Mapped[str] = mapped_column(String(8), Computed(_ROLE_EXPR, persisted=True))
    branch: Mapped[str] = mapped_column(String(6), Computed(_BRANCH_EXPR, persisted=True))
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey(_USER_FK, ondelete="RESTRICT"))
    status: Mapped[str] = mapped_column(String(10), server_default="open")
    assigned_at: Mapped[Timestamp | None]


class BoardUpgradeOffer(Base):
    """An invitation for a completed Legend to accept or decline the next upgraded board."""

    __tablename__ = "board_upgrade_offer"
    __table_args__ = (one_of("status", vocab.UPGRADE_OFFER_STATUSES),)

    id: Mapped[UUIDPk]
    user_id: Mapped[uuid.UUID] = _user_fk(cascade=True)
    from_group_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("community_group.id", ondelete="CASCADE"), index=True
    )
    target_group_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("community_group.id", ondelete="CASCADE"), index=True
    )
    target_level_id: Mapped[int] = mapped_column(
        ForeignKey("community_level.id", ondelete="RESTRICT")
    )
    status: Mapped[str] = mapped_column(String(10), server_default="pending")
    created_at: Mapped[CreatedAt]
    expires_at: Mapped[Timestamp | None]
    decided_at: Mapped[Timestamp | None]


class GroupReviewer(Base):
    """Members an administrator has authorised to decide reviews for a board (PRD §8)."""

    __tablename__ = "group_reviewer"

    group_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("community_group.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(_USER_FK, ondelete="CASCADE"), primary_key=True
    )
    granted_by: Mapped[uuid.UUID] = _user_fk()
    granted_at: Mapped[CreatedAt]


class ReviewType(Base):
    """Named, non-financial events a confirmation can record (PRD §8)."""

    __tablename__ = "review_type"

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(60))
    description: Mapped[str] = mapped_column(String(300))
    active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))


class StatusReview(Base):
    __tablename__ = "status_review"
    __table_args__ = (
        one_of("status", vocab.REVIEW_STATUSES),
        CheckConstraint("seat_index BETWEEN 1 AND 15", name="seat_index_range"),
        CheckConstraint(
            "decided_by IS NULL OR decided_by <> subject_user_id", name="not_own_review"
        ),
        CheckConstraint(
            "(status = 'pending') = (decided_by IS NULL AND decided_at IS NULL)",
            name="decision_recorded",
        ),
        CheckConstraint(
            "status <> 'declined' OR decision_reason IS NOT NULL", name="decline_has_reason"
        ),
        Index(
            "uq_status_review_one_pending",
            "group_id",
            "subject_user_id",
            "review_type_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
    )

    id: Mapped[UUIDPk]
    group_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("community_group.id", ondelete="CASCADE"), index=True
    )
    seat_index: Mapped[int] = mapped_column(SmallInteger)
    subject_user_id: Mapped[uuid.UUID] = _user_fk()
    review_type_id: Mapped[int] = mapped_column(ForeignKey("review_type.id", ondelete="RESTRICT"))
    status: Mapped[str] = mapped_column(String(10), server_default="pending")
    requested_by: Mapped[uuid.UUID | None] = _user_fk(nullable=True)
    decided_by: Mapped[uuid.UUID | None] = _user_fk(nullable=True)
    decision_reason: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[CreatedAt]
    decided_at: Mapped[Timestamp | None]


class StatusEvent(Base):
    """Auditable non-financial changes to a member's status, seat or level (PRD §17)."""

    __tablename__ = "status_event"

    id: Mapped[UUIDPk]
    subject_user_id: Mapped[uuid.UUID] = _user_fk()
    event_type: Mapped[str] = mapped_column(String(40))
    old_status: Mapped[str | None] = mapped_column(String(40))
    new_status: Mapped[str | None] = mapped_column(String(40))
    actor_user_id: Mapped[uuid.UUID | None] = _user_fk(nullable=True)
    reason: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[CreatedAt]


class AssignmentProposal(Base):
    """Administrator-proposed seat changes; a second administrator approves (PRD §10, §16)."""

    __tablename__ = "assignment_proposal"
    __table_args__ = (
        one_of("action", vocab.PROPOSAL_ACTIONS),
        one_of("status", vocab.PROPOSAL_STATUSES),
        CheckConstraint("seat_index BETWEEN 1 AND 15", name="seat_index_range"),
        CheckConstraint("(action = 'assign') = (user_id IS NOT NULL)", name="assign_has_member"),
        CheckConstraint("reviewed_by IS NULL OR reviewed_by <> proposed_by", name="second_person"),
        CheckConstraint(
            "(status IN ('pending', 'cancelled')) = (reviewed_by IS NULL)", name="review_recorded"
        ),
    )

    id: Mapped[UUIDPk]
    group_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("community_group.id", ondelete="CASCADE"), index=True
    )
    seat_index: Mapped[int] = mapped_column(SmallInteger)
    action: Mapped[str] = mapped_column(String(10))
    user_id: Mapped[uuid.UUID | None] = _user_fk(nullable=True)
    reason: Mapped[str] = mapped_column(String(500))
    proposed_by: Mapped[uuid.UUID] = _user_fk()
    proposed_at: Mapped[CreatedAt]
    status: Mapped[str] = mapped_column(String(10), server_default="pending")
    reviewed_by: Mapped[uuid.UUID | None] = _user_fk(nullable=True)
    reviewed_at: Mapped[Timestamp | None]
    review_note: Mapped[str | None] = mapped_column(String(500))


class Invitation(Base):
    """Expiring single-use onboarding links (PRD §12). Only the token's hash is stored."""

    __tablename__ = "invitation"

    id: Mapped[UUIDPk]
    inviter_user_id: Mapped[uuid.UUID] = _user_fk()
    token_hash: Mapped[bytes] = mapped_column(LargeBinary(32), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[Timestamp | None]
    used_by_user_id: Mapped[uuid.UUID | None] = _user_fk(nullable=True)
    revoked_at: Mapped[Timestamp | None]
    created_at: Mapped[CreatedAt]


# ---------------------------------------------------------------- gifting


class Gift(Base):
    """A gift from a Spark to the Legend of their board (brief §7).

    The Legend confirms the gift when the money arrives; a confirmation therefore
    means "I received this amount from this person". Disputes are recorded and
    resolved by an administrator. Amounts are stored as integer cents.
    """

    __tablename__ = "gift"
    __table_args__ = (
        one_of("status", vocab.GIFT_STATUSES),
        CheckConstraint("amount > 0", name="amount_positive"),
        CheckConstraint("giver_user_id <> recipient_user_id", name="not_self"),
        Index("ix_gift_group_status", "group_id", "status"),
    )

    id: Mapped[UUIDPk]
    group_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("community_group.id", ondelete="CASCADE"), index=True
    )
    giver_user_id: Mapped[uuid.UUID] = _user_fk()
    recipient_user_id: Mapped[uuid.UUID] = _user_fk()
    amount: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(10), server_default="pending")
    created_at: Mapped[CreatedAt]
    confirmed_at: Mapped[Timestamp | None]
    confirmed_by: Mapped[uuid.UUID | None] = _user_fk(nullable=True)
    disputed_at: Mapped[Timestamp | None]
    disputed_by: Mapped[uuid.UUID | None] = _user_fk(nullable=True)
    dispute_reason: Mapped[str | None] = mapped_column(String(1000))
    resolved_at: Mapped[Timestamp | None]
    resolved_by: Mapped[uuid.UUID | None] = _user_fk(nullable=True)
    resolution_note: Mapped[str | None] = mapped_column(String(1000))


# ---------------------------------------------------------------- chat


class ChatChannel(Base):
    __tablename__ = "chat_channel"

    id: Mapped[UUIDPk]
    group_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("community_group.id", ondelete="CASCADE"), unique=True
    )
    name: Mapped[str] = mapped_column(String(80))
    access_policy: Mapped[str] = mapped_column(String(20), server_default="group_members")
    last_seq: Mapped[int] = mapped_column(BigInteger, server_default="0")
    created_at: Mapped[CreatedAt]


class ChatMessage(Base):
    __tablename__ = "chat_message"
    __table_args__ = (
        UniqueConstraint("channel_id", "seq", name="uq_chat_message_channel_seq"),
        UniqueConstraint("sender_user_id", "client_message_id", name="uq_chat_message_client_id"),
        CheckConstraint("char_length(body) BETWEEN 1 AND 2000", name="body_length"),
        one_of("moderation_status", vocab.MESSAGE_MODERATION),
    )

    id: Mapped[UUIDPk]
    channel_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("chat_channel.id", ondelete="CASCADE"))
    seq: Mapped[int] = mapped_column(BigInteger)
    sender_user_id: Mapped[uuid.UUID] = _user_fk()
    client_message_id: Mapped[uuid.UUID]
    body: Mapped[str] = mapped_column(Text)
    moderation_status: Mapped[str] = mapped_column(String(10), server_default="visible")
    created_at: Mapped[CreatedAt]
    edited_at: Mapped[Timestamp | None]
    deleted_at: Mapped[Timestamp | None]


class ChatReadState(Base):
    __tablename__ = "chat_read_state"

    channel_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("chat_channel.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(_USER_FK, ondelete="CASCADE"), primary_key=True
    )
    last_read_seq: Mapped[int] = mapped_column(BigInteger, server_default="0")
    muted: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    updated_at: Mapped[CreatedAt]


class UserBlock(Base):
    __tablename__ = "user_block"
    __table_args__ = (CheckConstraint("blocker_user_id <> blocked_user_id", name="not_self"),)

    blocker_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(_USER_FK, ondelete="CASCADE"), primary_key=True
    )
    blocked_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(_USER_FK, ondelete="CASCADE"), primary_key=True
    )
    created_at: Mapped[CreatedAt]


# ---------------------------------------------------------------- moderation


class Report(Base):
    __tablename__ = "report"
    __table_args__ = (
        one_of("target_type", vocab.REPORT_TARGETS),
        one_of("category", vocab.REPORT_CATEGORIES),
        one_of("status", vocab.REPORT_STATUSES),
        CheckConstraint(
            "(target_type = 'message' AND target_message_id IS NOT NULL) OR "
            "(target_type = 'user' AND target_user_id IS NOT NULL)",
            name="target_present",
        ),
    )

    id: Mapped[UUIDPk]
    reporter_user_id: Mapped[uuid.UUID] = _user_fk()
    target_type: Mapped[str] = mapped_column(String(10))
    target_message_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("chat_message.id", ondelete="SET NULL")
    )
    target_user_id: Mapped[uuid.UUID | None] = _user_fk(nullable=True)
    category: Mapped[str] = mapped_column(String(16))
    details: Mapped[str | None] = mapped_column(String(1000))
    status: Mapped[str] = mapped_column(String(10), server_default="open", index=True)
    created_at: Mapped[CreatedAt]
    handled_by: Mapped[uuid.UUID | None] = _user_fk(nullable=True)
    handled_at: Mapped[Timestamp | None]
    outcome_note: Mapped[str | None] = mapped_column(String(1000))


class ModerationAction(Base):
    __tablename__ = "moderation_action"
    __table_args__ = (one_of("action", vocab.MODERATION_ACTIONS),)

    id: Mapped[UUIDPk]
    moderator_user_id: Mapped[uuid.UUID] = _user_fk()
    target_user_id: Mapped[uuid.UUID | None] = _user_fk(nullable=True)
    target_message_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("chat_message.id", ondelete="SET NULL")
    )
    report_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("report.id", ondelete="SET NULL")
    )
    action: Mapped[str] = mapped_column(String(20))
    reason: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[CreatedAt]
    expires_at: Mapped[Timestamp | None]


# ---------------------------------------------------------------- notifications


class Notification(Base):
    """In-app notifications, stored as an event type plus parameters and rendered per locale."""

    __tablename__ = "notification"
    __table_args__ = (Index("ix_notification_user_created", "user_id", text("created_at DESC")),)

    id: Mapped[UUIDPk]
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey(_USER_FK, ondelete="CASCADE"))
    event_type: Mapped[str] = mapped_column(String(40))
    params: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    read_at: Mapped[Timestamp | None]
    created_at: Mapped[CreatedAt]


class NotificationPreference(Base):
    __tablename__ = "notification_preference"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(_USER_FK, ondelete="CASCADE"), primary_key=True
    )
    event_type: Mapped[str] = mapped_column(String(40), primary_key=True)
    email_enabled: Mapped[bool] = mapped_column(Boolean)
    updated_at: Mapped[CreatedAt]


class Announcement(Base):
    __tablename__ = "announcement"

    id: Mapped[UUIDPk]
    title: Mapped[str] = mapped_column(String(120))
    body: Mapped[str] = mapped_column(Text)
    send_email: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    created_by: Mapped[uuid.UUID] = _user_fk()
    created_at: Mapped[CreatedAt]
    published_at: Mapped[Timestamp | None]


class EmailDelivery(Base):
    __tablename__ = "email_delivery"
    __table_args__ = (one_of("status", vocab.EMAIL_STATUSES),)

    id: Mapped[UUIDPk]
    user_id: Mapped[uuid.UUID | None] = _user_fk(nullable=True, cascade=True)
    template: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(10), server_default="queued", index=True)
    attempts: Mapped[int] = mapped_column(Integer, server_default="0")
    last_error: Mapped[str | None] = mapped_column(String(500))
    provider_message_id: Mapped[str | None] = mapped_column(String(200))
    announcement_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("announcement.id", ondelete="SET NULL"), index=True
    )
    notification_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("notification.id", ondelete="CASCADE"), index=True
    )
    created_at: Mapped[CreatedAt]
    sent_at: Mapped[Timestamp | None]


# ---------------------------------------------------------------- support and admin


class SupportRequest(Base):
    __tablename__ = "support_request"
    __table_args__ = (
        one_of("category", vocab.SUPPORT_CATEGORIES),
        one_of("status", vocab.SUPPORT_STATUSES),
    )

    id: Mapped[UUIDPk]
    user_id: Mapped[uuid.UUID | None] = _user_fk(nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String(254))
    category: Mapped[str] = mapped_column(String(12))
    subject: Mapped[str] = mapped_column(String(120))
    body: Mapped[str] = mapped_column(String(4000))
    status: Mapped[str] = mapped_column(String(12), server_default="open", index=True)
    created_at: Mapped[CreatedAt]
    handled_by: Mapped[uuid.UUID | None] = _user_fk(nullable=True)
    handled_at: Mapped[Timestamp | None]
    resolution_note: Mapped[str | None] = mapped_column(String(1000))


class AccountClosureRequest(Base):
    __tablename__ = "account_closure_request"
    __table_args__ = (
        one_of("status", vocab.CLOSURE_STATUSES),
        Index(
            "uq_account_closure_one_pending",
            "user_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
    )

    id: Mapped[UUIDPk]
    user_id: Mapped[uuid.UUID] = _user_fk()
    reason: Mapped[str | None] = mapped_column(String(1000))
    status: Mapped[str] = mapped_column(String(10), server_default="pending")
    created_at: Mapped[CreatedAt]
    processed_by: Mapped[uuid.UUID | None] = _user_fk(nullable=True)
    processed_at: Mapped[Timestamp | None]
    note: Mapped[str | None] = mapped_column(String(1000))


class AppConfig(Base):
    """Configurable labels and feature flags (PRD §16 Configuration)."""

    __tablename__ = "app_config"

    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[Any] = mapped_column(JSONB)
    updated_by: Mapped[uuid.UUID | None] = _user_fk(nullable=True)
    updated_at: Mapped[CreatedAt]


class AuditLog(Base):
    """Append-only, hash-chained log of sensitive actions.

    `seq`, `prev_hash`, `hash` and `created_at` are set by a database trigger;
    another trigger rejects UPDATE, DELETE and TRUNCATE. Rows hold IDs, never
    names or contact details.
    """

    __tablename__ = "audit_log"

    id: Mapped[UUIDPk]
    seq: Mapped[int] = mapped_column(BigInteger, unique=True, server_default=FetchedValue())
    actor_user_id: Mapped[uuid.UUID | None] = _user_fk(nullable=True)
    approver_user_id: Mapped[uuid.UUID | None] = _user_fk(nullable=True)
    action: Mapped[str] = mapped_column(String(60), index=True)
    target_type: Mapped[str] = mapped_column(String(30))
    target_id: Mapped[str | None] = mapped_column(String(64))
    reason: Mapped[str | None] = mapped_column(String(500))
    metadata_: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSONB, server_default=text("'{}'::jsonb")
    )
    created_at: Mapped[CreatedAt]
    prev_hash: Mapped[bytes] = mapped_column(LargeBinary(32), server_default=FetchedValue())
    hash: Mapped[bytes] = mapped_column(LargeBinary(32), server_default=FetchedValue())
