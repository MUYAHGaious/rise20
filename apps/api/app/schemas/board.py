"""Dashboard, journey, the 15-seat board, member cards and status reviews (PRD §7-§9, §15)."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import Field

from app.domain.board import Branch, Role
from app.domain.vocab import (
    AccountStatus,
    GiftStatus,
    ReviewStatus,
    SeatStatus,
    UpgradeOfferStatus,
)
from app.schemas.common import (
    GroupRef,
    Initials,
    LevelRef,
    MemberRef,
    Reason,
    RequestModel,
    ResponseModel,
)

# ---------------------------------------------------------------- journey

type JourneyState = Literal["completed", "current", "upcoming"]


class JourneyLevel(ResponseModel):
    code: str
    display_name: str
    state: JourneyState


class LevelChange(ResponseModel):
    level: LevelRef
    changed_at: datetime
    reason: str | None


class Journey(ResponseModel):
    """All five levels in order, with the member's current one marked (PRD §9)."""

    levels: list[JourneyLevel] = Field(min_length=5, max_length=5)
    history: list[LevelChange]


# ---------------------------------------------------------------- board


class SeatReview(ResponseModel):
    type_name: str = Field(examples=["Profile reviewed"])
    status: ReviewStatus


class SeatView(ResponseModel):
    index: int = Field(ge=1, le=15)
    role: Role
    branch: Branch
    tier: int = Field(ge=0, le=3)
    position: int = Field(ge=1, le=4, description="Position within this branch and tier.")
    of: int = Field(ge=1, le=4, description="Seats in this branch and tier.")
    status: SeatStatus
    occupant: MemberRef | None = Field(description="Absent for an open seat.")
    review: SeatReview | None
    accessible_label: str = Field(
        examples=["Left branch, Spark 2 of 4: Marie D. (MD), Profile reviewed: confirmed"]
    )


class MyBoardSummary(ResponseModel):
    group: GroupRef
    seat_index: int = Field(ge=1, le=15)
    role: Role
    status: SeatStatus


class MyBoardList(ResponseModel):
    items: list[MyBoardSummary]


class SystemRecipientOut(ResponseModel):
    """RISE 20 System account holding Gift #1 on a Level 3 (ASCEND) board."""

    collector: MemberRef
    status: Literal["open", "pending"]
    giver_member_id: uuid.UUID | None = None


class BoardView(ResponseModel):
    group: GroupRef
    seats: list[SeatView] = Field(min_length=15, max_length=15)
    my_seat_index: int | None = Field(ge=1, le=15)
    system_recipient: SystemRecipientOut | None = None


class PublicSeatView(ResponseModel):
    """One seat as a visitor sees it: initials and role, nothing private."""

    index: int = Field(ge=1, le=15)
    role: Role
    branch: Branch
    tier: int = Field(ge=0, le=3)
    position: int = Field(ge=1, le=4, description="Position within this branch and tier.")
    of: int = Field(ge=1, le=4, description="Seats in this branch and tier.")
    status: SeatStatus
    occupant: MemberRef | None = Field(description="Absent for an open seat.")
    accessible_label: str = Field(examples=["Left branch, Spark 2 of 4: Marie D. (MD), Pending"])


class PublicBoardView(ResponseModel):
    """A board for a share link: no reviews, no contact details, no viewer."""

    group: GroupRef
    seats: list[PublicSeatView] = Field(min_length=15, max_length=15)
    filled: int = Field(ge=0, le=15)
    confirmed: int = Field(ge=0, le=15)


class PositionList(ResponseModel):
    items: list[SeatView]


class GroupMember(MemberRef):
    role: Role
    seat_index: int = Field(ge=1, le=15)


class GroupMemberList(ResponseModel):
    items: list[GroupMember]


# ---------------------------------------------------------------- member card


class MemberContact(ResponseModel):
    """Each field is present only if the member shared it with the viewer (PRD §7.2)."""

    phone: str | None = None
    whatsapp_url: str | None = Field(default=None, examples=["https://wa.me/237670000000"])
    email: str | None = None


class MemberCard(ResponseModel):
    member_id: uuid.UUID
    display_name: str
    username: str
    initials: Initials
    avatar_url: str | None = None
    role: Role | None
    level: LevelRef | None
    group: GroupRef | None
    seat_status: SeatStatus | None
    country: str | None = Field(description="Present only if the member's setting allows it.")
    contact: MemberContact


# ---------------------------------------------------------------- dashboard


class DashboardSummary(ResponseModel):
    display_name: str
    initials: Initials
    account_status: AccountStatus
    email_verified: bool
    level: LevelRef | None
    role: Role | None
    group: GroupRef | None
    seat_status: SeatStatus | None
    unread_notifications: int = Field(ge=0)
    unread_chat: int = Field(ge=0)
    journey: Journey


class ActivityItem(ResponseModel):
    id: uuid.UUID
    event_type: str = Field(examples=["review.confirmed", "group.assigned", "level.updated"])
    params: dict[str, str]
    created_at: datetime


class ActivityPage(ResponseModel):
    items: list[ActivityItem]
    next_cursor: str | None


# ---------------------------------------------------------------- status reviews


class ReviewType(ResponseModel):
    code: str
    name: str
    description: str
    active: bool


class ReviewTypeList(ResponseModel):
    items: list[ReviewType]


class StatusReviewCreate(RequestModel):
    member_id: uuid.UUID
    review_type_code: str = Field(max_length=40)


class StatusReviewDecision(RequestModel):
    decision: Literal["confirm", "decline"]
    reason: Reason | None = Field(default=None, description="Required when declining.")


class StatusReviewOut(ResponseModel):
    id: uuid.UUID
    member: MemberRef
    group: GroupRef
    seat_index: int = Field(ge=1, le=15)
    review_type: ReviewType
    status: ReviewStatus
    created_at: datetime
    decided_at: datetime | None
    decided_by: MemberRef | None
    decision_reason: str | None


class StatusReviewPage(ResponseModel):
    items: list[StatusReviewOut]
    next_cursor: str | None


class StatusReviewQuery(RequestModel):
    status: ReviewStatus | None = None
    group_id: uuid.UUID | None = None
    cursor: str | None = Field(default=None, max_length=200)
    limit: int = Field(default=20, ge=1, le=100)


class BoardUpgradeOfferOut(ResponseModel):
    id: uuid.UUID
    from_board_name: str
    target_board: GroupRef
    status: UpgradeOfferStatus
    created_at: datetime
    expires_at: datetime | None
    decided_at: datetime | None


class PendingBoardUpgrade(ResponseModel):
    offer: BoardUpgradeOfferOut | None


class BoardUpgradeDecision(RequestModel):
    decision: Literal["accept"] = "accept"


# ---------------------------------------------------------------- gifts


class GiftOut(ResponseModel):
    id: uuid.UUID
    group: GroupRef
    giver: MemberRef
    recipient: MemberRef
    amount: int = Field(ge=1, description="Amount in cents.")
    status: GiftStatus
    created_at: datetime
    confirmed_at: datetime | None
    disputed_at: datetime | None
    dispute_reason: str | None
    resolved_at: datetime | None
    resolution_note: str | None


class GiftCreate(RequestModel):
    group_id: uuid.UUID


class GiftDispute(RequestModel):
    reason: Reason = Field(description="Why the gift is disputed.")


class GiftResolve(RequestModel):
    note: Reason = Field(description="How the dispute was resolved.")


class GiftPage(ResponseModel):
    items: list[GiftOut]
    next_cursor: str | None


class GiftConfig(ResponseModel):
    """Entry amounts per level (cents) and the configured timers, for display."""

    entry_amounts: dict[str, int]
    gift_payment_hours: int
    advancement_hours: int


class GiftQuery(RequestModel):
    group_id: uuid.UUID | None = None
    status: GiftStatus | None = None
    cursor: str | None = Field(default=None, max_length=200)
    limit: int = Field(default=20, ge=1, le=100)
