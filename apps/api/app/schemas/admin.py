"""Administration console (PRD §16). Every change carries a reason and is audited."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import Field

from app.domain.board import Branch, Role
from app.domain.vocab import (
    AccountStatus,
    ClosureStatus,
    EmailStatus,
    GroupStatus,
    ModerationActionType,
    ProposalAction,
    ProposalStatus,
    ReportCategory,
    ReportStatus,
    ReportTarget,
    StaffRole,
    SupportCategory,
    SupportStatus,
)
from app.schemas.board import ReviewType
from app.schemas.common import (
    CountryCode,
    DisplayName,
    Email,
    GroupRef,
    Initials,
    LevelRef,
    MemberRef,
    Password,
    Reason,
    RequestModel,
    ResponseModel,
    Username,
)

# ---------------------------------------------------------------- overview


class AccountCounts(ResponseModel):
    registered: int
    verified: int
    active: int
    suspended: int


class GroupCounts(ResponseModel):
    active_groups: int
    seats_filled: int
    seats_total: int


class EmailCounts(ResponseModel):
    queued: int
    failed_last_24h: int


class AdminOverview(ResponseModel):
    accounts: AccountCounts
    groups: GroupCounts
    open_reports: int
    pending_reviews: int
    pending_proposals: int
    pending_closures: int
    open_support_requests: int
    email: EmailCounts
    audit_chain_intact: bool
    database_ok: bool


# ---------------------------------------------------------------- members


class AdminMemberRow(ResponseModel):
    id: uuid.UUID
    username: str
    display_name: str
    initials: Initials
    email: str
    role: StaffRole
    account_status: AccountStatus
    email_verified: bool
    level: LevelRef | None
    group: GroupRef | None
    created_by_admin: bool = False
    created_at: datetime


class AdminMemberPage(ResponseModel):
    items: list[AdminMemberRow]
    next_cursor: str | None


class AdminMemberQuery(RequestModel):
    q: str | None = Field(default=None, min_length=2, max_length=254)
    status: AccountStatus | None = None
    role: StaffRole | None = None
    cursor: str | None = Field(default=None, max_length=200)
    limit: int = Field(default=25, ge=1, le=100)


class AdminMemberDetail(AdminMemberRow):
    country: str
    seat_index: int | None
    open_reports_about: int
    recent_status_events: list[StatusEventOut]


class StatusEventOut(ResponseModel):
    event_type: str
    old_status: str | None
    new_status: str | None
    actor: MemberRef | None
    reason: str | None
    created_at: datetime


class MemberStatusChange(RequestModel):
    status: Literal["active", "suspended"]
    reason: Reason


class MemberLevelChange(RequestModel):
    level_code: str = Field(max_length=20)
    reason: Reason


class MemberRoleChange(RequestModel):
    role: StaffRole
    reason: Reason


class AdminMemberCreate(RequestModel):
    display_name: DisplayName
    username: Username
    email: Email
    password: Password
    country: CountryCode = "CM"
    phone: str | None = Field(default=None, max_length=40)
    whatsapp: str | None = Field(default=None, max_length=40)
    level_code: str | None = Field(default=None, max_length=20)
    legend_group_id: uuid.UUID | None = None
    displace_existing_legend: bool = True
    reason: Reason


class AdminMemberUpdate(RequestModel):
    display_name: DisplayName | None = None
    username: Username | None = None
    email: Email | None = None
    password: Password | None = None
    country: CountryCode | None = None
    phone: str | None = Field(default=None, max_length=40)
    whatsapp: str | None = Field(default=None, max_length=40)
    reason: Reason


class GroupLegendAssign(RequestModel):
    member_id: uuid.UUID
    displace_existing_legend: bool = True
    reason: Reason


# ---------------------------------------------------------------- groups and seats


class AdminGroupRow(ResponseModel):
    id: uuid.UUID
    name: str
    level: LevelRef
    status: GroupStatus
    seats_filled: int = Field(ge=0, le=15)
    created_at: datetime


class AdminGroupList(ResponseModel):
    items: list[AdminGroupRow]


class GroupCreate(RequestModel):
    name: str = Field(min_length=3, max_length=80)
    level_code: str = Field(max_length=20)
    reason: Reason


class GroupUpdate(RequestModel):
    name: str | None = Field(default=None, min_length=3, max_length=80)
    status: GroupStatus | None = None
    reason: Reason


class ReviewerGrant(RequestModel):
    member_id: uuid.UUID
    reason: Reason


class AdminGroupDetail(AdminGroupRow):
    reviewers: list[MemberRef]


class ProposalCreate(RequestModel):
    group_id: uuid.UUID
    seat_index: int = Field(ge=1, le=15)
    action: ProposalAction
    member_id: uuid.UUID | None = Field(default=None, description="Required for `assign`.")
    reason: Reason


class ProposalDecision(RequestModel):
    decision: Literal["approve", "reject"]
    note: str | None = Field(default=None, max_length=500)


class ProposalOut(ResponseModel):
    id: uuid.UUID
    group: GroupRef
    seat_index: int = Field(ge=1, le=15)
    action: ProposalAction
    member: MemberRef | None
    reason: str
    status: ProposalStatus
    proposed_by: MemberRef
    proposed_at: datetime
    reviewed_by: MemberRef | None
    reviewed_at: datetime | None
    review_note: str | None


class ProposalPage(ResponseModel):
    items: list[ProposalOut]
    next_cursor: str | None


class ProposalQuery(RequestModel):
    status: ProposalStatus | None = None
    group_id: uuid.UUID | None = None
    cursor: str | None = Field(default=None, max_length=200)
    limit: int = Field(default=25, ge=1, le=100)


class DemoSeat(ResponseModel):
    index: int = Field(ge=1, le=15)
    role: Role
    branch: Branch
    label: str = Field(examples=["Demo member 4"])


class ReorganisationDemo(ResponseModel):
    """PRD §10 illustration on fictional data only. Nothing is saved."""

    original: list[DemoSeat] = Field(min_length=15, max_length=15)
    left_board: list[DemoSeat] = Field(min_length=7, max_length=15)
    right_board: list[DemoSeat] = Field(min_length=7, max_length=15)
    note: str


# ---------------------------------------------------------------- moderation


class AdminReportRow(ResponseModel):
    id: uuid.UUID
    reporter: MemberRef
    target_type: ReportTarget
    target_member: MemberRef | None
    target_message_id: uuid.UUID | None
    target_message_excerpt: str | None
    category: ReportCategory
    details: str | None
    status: ReportStatus
    created_at: datetime
    handled_by: MemberRef | None
    handled_at: datetime | None
    outcome_note: str | None


class AdminReportPage(ResponseModel):
    items: list[AdminReportRow]
    next_cursor: str | None


class AdminReportQuery(RequestModel):
    status: ReportStatus | None = None
    cursor: str | None = Field(default=None, max_length=200)
    limit: int = Field(default=25, ge=1, le=100)


class ReportResolution(RequestModel):
    outcome: Literal["actioned", "dismissed"]
    note: Reason


class ModerationActionCreate(RequestModel):
    action: ModerationActionType
    target_member_id: uuid.UUID | None = None
    target_message_id: uuid.UUID | None = None
    report_id: uuid.UUID | None = None
    reason: Reason
    expires_at: datetime | None = Field(default=None, description="For temporary restrictions.")


class ModerationActionOut(ResponseModel):
    id: uuid.UUID
    action: ModerationActionType
    target_member: MemberRef | None
    target_message_id: uuid.UUID | None
    reason: str
    moderator: MemberRef
    created_at: datetime
    expires_at: datetime | None


# ---------------------------------------------------------------- announcements


class AnnouncementCreate(RequestModel):
    title: str = Field(min_length=3, max_length=120)
    body: str = Field(min_length=3, max_length=5000)
    send_email: bool = False
    publish: bool = True


class AdminAnnouncementRow(ResponseModel):
    id: uuid.UUID
    title: str
    send_email: bool
    created_by: MemberRef
    created_at: datetime
    published_at: datetime | None


class AdminAnnouncementList(ResponseModel):
    items: list[AdminAnnouncementRow]


class DeliveryCounts(ResponseModel):
    """Email delivery status for one announcement (PRD §16 Notifications)."""

    announcement_id: uuid.UUID
    counts: dict[EmailStatus, int]


# ---------------------------------------------------------------- invitations


class InvitationMonitoring(ResponseModel):
    """Aggregate onboarding figures for abuse detection (PRD §16). No per-member rankings."""

    created_last_7_days: int
    used_last_7_days: int
    expired_last_7_days: int
    revoked_last_7_days: int
    rate_limited_last_7_days: int


class AdminInvitationRow(ResponseModel):
    id: uuid.UUID
    inviter: MemberRef
    status: Literal["active", "used", "expired", "revoked"]
    created_at: datetime
    expires_at: datetime


class AdminInvitationPage(ResponseModel):
    items: list[AdminInvitationRow]
    next_cursor: str | None


class RevokeRequest(RequestModel):
    reason: Reason


# ---------------------------------------------------------------- audit


class AuditEntry(ResponseModel):
    seq: int
    actor: MemberRef | None
    approver: MemberRef | None
    action: str
    target_type: str
    target_id: str | None
    reason: str | None
    metadata: dict[str, Any]
    created_at: datetime


class AuditPage(ResponseModel):
    items: list[AuditEntry]
    next_cursor: str | None


class AuditQuery(RequestModel):
    action: str | None = Field(default=None, max_length=60)
    actor_id: uuid.UUID | None = None
    target_type: str | None = Field(default=None, max_length=30)
    target_id: str | None = Field(default=None, max_length=64)
    since: datetime | None = None
    until: datetime | None = None
    cursor: str | None = Field(default=None, max_length=200)
    limit: int = Field(default=50, ge=1, le=200)


class AuditVerification(ResponseModel):
    intact: bool
    first_broken_seq: int | None
    rows_checked: int
    checked_at: datetime


# ---------------------------------------------------------------- configuration


class ConfigEntry(ResponseModel):
    key: str
    value: Any
    updated_at: datetime
    updated_by: MemberRef | None


class ConfigList(ResponseModel):
    items: list[ConfigEntry]


class ConfigUpdate(RequestModel):
    value: Any
    reason: Reason


class ReviewTypeCreate(RequestModel):
    code: str = Field(pattern=r"^[a-z][a-z0-9_]{2,39}$")
    name: str = Field(min_length=3, max_length=60)
    description: str = Field(min_length=3, max_length=300)
    reason: Reason


class ReviewTypeUpdate(RequestModel):
    name: str | None = Field(default=None, min_length=3, max_length=60)
    description: str | None = Field(default=None, min_length=3, max_length=300)
    active: bool | None = None
    reason: Reason


class AdminReviewTypeList(ResponseModel):
    items: list[ReviewType]


# ---------------------------------------------------------------- support and closures


class AdminSupportRow(ResponseModel):
    id: uuid.UUID
    member: MemberRef | None
    contact_email: str | None
    category: SupportCategory
    subject: str
    body: str
    status: SupportStatus
    created_at: datetime
    handled_by: MemberRef | None
    resolution_note: str | None


class AdminSupportPage(ResponseModel):
    items: list[AdminSupportRow]
    next_cursor: str | None


class SupportUpdate(RequestModel):
    status: SupportStatus
    resolution_note: str | None = Field(default=None, max_length=1000)


class AdminClosureRow(ResponseModel):
    id: uuid.UUID
    member: MemberRef
    reason: str | None
    status: ClosureStatus
    created_at: datetime
    processed_by: MemberRef | None
    processed_at: datetime | None
    note: str | None


class AdminClosureList(ResponseModel):
    items: list[AdminClosureRow]


class ClosureDecision(RequestModel):
    decision: Literal["complete", "reject"]
    note: Reason


AdminMemberDetail.model_rebuild()
