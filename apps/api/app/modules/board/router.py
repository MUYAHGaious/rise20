"""Boards, member cards, dashboard, journey and status reviews."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query
from fastapi.responses import Response
from sqlalchemy import and_, func, or_, select

from app import audit
from app.db.models import (
    BoardUpgradeOffer,
    ChatChannel,
    ChatMessage,
    ChatReadState,
    CommunityGroup,
    CommunityLevel,
    Gift,
    GroupPosition,
    GroupReviewer,
    Notification,
    ReviewType,
    StatusEvent,
    StatusReview,
    User,
    UserAvatar,
)
from app.domain.board import seat
from app.domain.initials import initials
from app.errors import ApiError
from app.modules.board.gifting import (
    advancement_hours,
    confirm_gift,
    confirm_seat_and_sync_gift,
    create_gift,
    decide_upgrade_offer,
    dispute_gift,
    entry_amounts,
    gift_payment_hours,
    is_managed_system_account,
    maybe_advance_upline,
    maybe_auto_split,
    maybe_offer_legend_upgrade,
    pending_upgrade_offer,
    remind_gift,
    resolve_gift,
    split_board,
)
from app.modules.board.service import (
    board_view,
    group_or_404,
    is_reviewer,
    member_card,
    public_board,
    require_view,
    seat_of,
    seats_of,
)
from app.modules.common import (
    decode_cursor,
    encode_cursor,
    group_ref,
    member_ref,
    users_by_id,
)
from app.modules.notifications.service import notify
from app.modules.profile.views import level_ref
from app.schemas.board import (
    ActivityItem,
    ActivityPage,
    BoardUpgradeDecision,
    BoardUpgradeOfferOut,
    BoardView,
    DashboardSummary,
    GiftConfig,
    GiftCreate,
    GiftDispute,
    GiftOut,
    GiftPage,
    GiftQuery,
    GiftResolve,
    GroupMember,
    GroupMemberList,
    Journey,
    JourneyLevel,
    LevelChange,
    MemberCard,
    MyBoardList,
    MyBoardSummary,
    PendingBoardUpgrade,
    PositionList,
    PublicBoardView,
    ReviewTypeList,
    StatusReviewCreate,
    StatusReviewDecision,
    StatusReviewOut,
    StatusReviewPage,
    StatusReviewQuery,
)
from app.schemas.board import ReviewType as ReviewTypeOut
from app.schemas.common import CursorQuery, LevelRef
from app.security.sessions import STAFF, Db, Member, now

router = APIRouter(tags=["groups"])

# ---------------------------------------------------------------- boards


@router.get("/groups/mine", response_model=MyBoardList, operation_id="listMyBoards")
def list_my_boards(current: Member, db: Db) -> MyBoardList:
    # Return active boards in ascending level order (GENESIS -> IGNITE -> ...).
    positions = list(reversed(seats_of(db, current.user.id, active_only=True)))
    items: list[MyBoardSummary] = []
    for p in positions:
        group = db.get(CommunityGroup, p.group_id)
        if group is None:
            continue
        items.append(
            MyBoardSummary(
                group=group_ref(db, group),
                seat_index=p.seat_index,
                role=seat(p.seat_index).role,
                status=p.status,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
            )
        )
    return MyBoardList(items=items)


@router.get("/groups/current", response_model=BoardView, operation_id="getCurrentBoard")
def current_board(current: Member, db: Db) -> BoardView:
    mine = seat_of(db, current.user.id)
    if mine is None:
        raise ApiError(404, "You're not on a board yet.", code="no_board")
    return board_view(db, group_or_404(db, mine.group_id), current.user)


@router.get("/groups/{group_id}", response_model=BoardView, operation_id="getBoard")
def get_board(group_id: uuid.UUID, current: Member, db: Db) -> BoardView:
    return board_view(db, require_view(db, current.user, group_id), current.user)


@router.get(
    "/boards/{group_id}",
    response_model=PublicBoardView,
    operation_id="getPublicBoard",
    tags=["boards"],
)
def public_board_route(group_id: uuid.UUID, db: Db) -> PublicBoardView:
    """A board for a share link: anyone with the link may look, no sign-in."""
    return public_board(db, group_or_404(db, group_id))


@router.get(
    "/groups/{group_id}/positions", response_model=PositionList, operation_id="listPositions"
)
def list_positions(group_id: uuid.UUID, current: Member, db: Db) -> PositionList:
    return PositionList(
        items=board_view(db, require_view(db, current.user, group_id), current.user).seats
    )


@router.get(
    "/groups/{group_id}/members", response_model=GroupMemberList, operation_id="listGroupMembers"
)
def list_members(group_id: uuid.UUID, current: Member, db: Db) -> GroupMemberList:
    require_view(db, current.user, group_id)
    positions = list(
        db.execute(
            select(GroupPosition)
            .where(GroupPosition.group_id == group_id, GroupPosition.user_id.is_not(None))
            .order_by(GroupPosition.seat_index)
        ).scalars()
    )
    users = users_by_id(db, {p.user_id for p in positions if p.user_id})
    items: list[GroupMember] = []
    for p in positions:
        u = users[p.user_id] if p.user_id else None
        if u is None:
            continue
        ref = member_ref(u)
        items.append(
            GroupMember(
                member_id=ref.member_id,
                display_name=ref.display_name,
                initials=ref.initials,
                role=seat(p.seat_index).role,
                seat_index=p.seat_index,
            )
        )
    return GroupMemberList(items=items)


@router.get(
    "/members/{member_id}/public-profile",
    response_model=MemberCard,
    operation_id="getMemberCard",
    tags=["members"],
)
def get_member_card(member_id: uuid.UUID, current: Member, db: Db) -> MemberCard:
    return member_card(db, current.user, member_id)


@router.get(
    "/members/{member_id}/avatar",
    operation_id="getMemberAvatar",
    tags=["members"],
    response_class=Response,
)
def get_member_avatar(member_id: uuid.UUID, db: Db) -> Response:
    user = db.get(User, member_id)
    if user is None or user.account_status == "closed":
        raise ApiError(404, "No profile picture.")
    avatar = db.get(UserAvatar, member_id)
    if avatar is None:
        raise ApiError(404, "No profile picture.")
    return Response(
        content=avatar.data,
        media_type=avatar.content_type,
        headers={
            "Cache-Control": "public, max-age=86400",
            "X-Content-Type-Options": "nosniff",
        },
    )


# ---------------------------------------------------------------- journey and dashboard


def journey(db: Db, user: User) -> Journey:
    levels = list(
        db.execute(
            select(CommunityLevel).where(CommunityLevel.active).order_by(CommunityLevel.sort_order)
        ).scalars()
    )
    current = db.get(CommunityLevel, user.current_level_id) if user.current_level_id else None
    out: list[JourneyLevel] = []
    for lvl in levels:
        if current is None or lvl.sort_order > current.sort_order:
            state = "upcoming"
        elif lvl.id == current.id:
            state = "current"
        else:
            state = "completed"
        out.append(JourneyLevel(code=lvl.code, display_name=lvl.display_name, state=state))
    by_code = {lvl.code: lvl for lvl in levels}
    history: list[LevelChange] = []
    for ev in db.execute(
        select(StatusEvent)
        .where(StatusEvent.subject_user_id == user.id, StatusEvent.event_type == "level.updated")
        .order_by(StatusEvent.created_at.desc())
    ).scalars():
        lvl = by_code.get(ev.new_status or "")
        if lvl:
            history.append(
                LevelChange(
                    level=LevelRef(code=lvl.code, display_name=lvl.display_name),
                    changed_at=ev.created_at,
                    reason=ev.reason,
                )
            )  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
    if current is not None and not history:
        history.append(
            LevelChange(
                level=LevelRef(code=current.code, display_name=current.display_name),
                changed_at=user.created_at,
                reason=None,
            )
        )  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
    return Journey(levels=out, history=history)


@router.get("/journey", response_model=Journey, operation_id="getJourney", tags=["dashboard"])
def get_journey(current: Member, db: Db) -> Journey:
    return journey(db, current.user)


def unread_chat(db: Db, user_id: uuid.UUID) -> int:
    group_ids = [p.group_id for p in seats_of(db, user_id)]
    if not group_ids:
        return 0
    channels = list(
        db.execute(select(ChatChannel).where(ChatChannel.group_id.in_(group_ids))).scalars()
    )
    total = 0
    for channel in channels:
        state = db.get(ChatReadState, (channel.id, user_id))
        last_read = state.last_read_seq if state else 0
        total += db.execute(
            select(func.count())
            .select_from(ChatMessage)
            .where(
                ChatMessage.channel_id == channel.id,
                ChatMessage.seq > last_read,
                ChatMessage.sender_user_id != user_id,
                ChatMessage.moderation_status == "visible",
            )
        ).scalar_one()
    return total


@router.get(
    "/dashboard/summary",
    response_model=DashboardSummary,
    operation_id="getDashboardSummary",
    tags=["dashboard"],
)
def dashboard_summary(current: Member, db: Db) -> DashboardSummary:
    user = current.user
    mine = seat_of(db, user.id)
    group = db.get(CommunityGroup, mine.group_id) if mine else None
    unread = db.execute(
        select(func.count())
        .select_from(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
    ).scalar_one()
    return DashboardSummary(
        display_name=user.display_name,
        initials=initials(user.display_name),
        account_status=user.account_status,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
        email_verified=user.email_verified_at is not None,
        level=level_ref(db, user.current_level_id),
        role=seat(mine.seat_index).role if mine else None,
        group=group_ref(db, group) if group else None,
        seat_status=mine.status if mine else None,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
        unread_notifications=unread,
        unread_chat=unread_chat(db, user.id),
        journey=journey(db, user),
    )


@router.get(
    "/dashboard/activity",
    response_model=ActivityPage,
    operation_id="getDashboardActivity",
    tags=["dashboard"],
)
def dashboard_activity(current: Member, db: Db, q: Annotated[CursorQuery, Query()]) -> ActivityPage:
    stmt = select(Notification).where(Notification.user_id == current.user.id)
    after = decode_cursor(q.cursor)
    if after:
        stmt = stmt.where(
            or_(
                Notification.created_at < after[0],
                and_(Notification.created_at == after[0], Notification.id < after[1]),
            )
        )
    rows = list(
        db.execute(
            stmt.order_by(Notification.created_at.desc(), Notification.id.desc()).limit(q.limit + 1)
        ).scalars()
    )
    more = len(rows) > q.limit
    rows = rows[: q.limit]
    return ActivityPage(
        items=[
            ActivityItem(
                id=n.id,
                event_type=n.event_type,
                params={k: str(v) for k, v in n.params.items()},
                created_at=n.created_at,
            )
            for n in rows
        ],
        next_cursor=encode_cursor(rows[-1].created_at, rows[-1].id) if more and rows else None,
    )


# ---------------------------------------------------------------- status reviews (PRD §8)


def _type_out(t: ReviewType) -> ReviewTypeOut:
    return ReviewTypeOut(code=t.code, name=t.name, description=t.description, active=t.active)


@router.get(
    "/review-types", response_model=ReviewTypeList, operation_id="listReviewTypes", tags=["reviews"]
)
def review_types(current: Member, db: Db) -> ReviewTypeList:
    return ReviewTypeList(
        items=[
            _type_out(t)
            for t in db.execute(
                select(ReviewType).where(ReviewType.active).order_by(ReviewType.id)
            ).scalars()
        ]
    )


def _review_out(db: Db, r: StatusReview) -> StatusReviewOut:
    users = users_by_id(db, {r.subject_user_id} | ({r.decided_by} if r.decided_by else set()))
    t = db.get(ReviewType, r.review_type_id)
    group = db.get(CommunityGroup, r.group_id)
    assert t is not None
    assert group is not None
    return StatusReviewOut(
        id=r.id,
        member=member_ref(users[r.subject_user_id]),
        group=group_ref(db, group),
        seat_index=r.seat_index,
        review_type=_type_out(t),
        status=r.status,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
        created_at=r.created_at,
        decided_at=r.decided_at,
        decided_by=member_ref(users[r.decided_by]) if r.decided_by else None,
        decision_reason=r.decision_reason,
    )


@router.get(
    "/status-reviews",
    response_model=StatusReviewPage,
    operation_id="listStatusReviews",
    tags=["reviews"],
)
def list_reviews(
    current: Member, db: Db, q: Annotated[StatusReviewQuery, Query()]
) -> StatusReviewPage:
    stmt = select(StatusReview)
    if current.user.role not in STAFF:
        groups = select(GroupReviewer.group_id).where(GroupReviewer.user_id == current.user.id)
        stmt = stmt.where(StatusReview.group_id.in_(groups))
    if q.status:
        stmt = stmt.where(StatusReview.status == q.status)
    if q.group_id:
        stmt = stmt.where(StatusReview.group_id == q.group_id)
    stmt = stmt.where(StatusReview.subject_user_id != current.user.id)
    after = decode_cursor(q.cursor)
    if after:
        stmt = stmt.where(
            or_(
                StatusReview.created_at < after[0],
                and_(StatusReview.created_at == after[0], StatusReview.id < after[1]),
            )
        )
    rows = list(
        db.execute(
            stmt.order_by(StatusReview.created_at.desc(), StatusReview.id.desc()).limit(q.limit + 1)
        ).scalars()
    )
    more = len(rows) > q.limit
    rows = rows[: q.limit]
    return StatusReviewPage(
        items=[_review_out(db, r) for r in rows],
        next_cursor=encode_cursor(rows[-1].created_at, rows[-1].id) if more and rows else None,
    )


@router.post(
    "/status-reviews",
    status_code=201,
    response_model=StatusReviewOut,
    operation_id="createStatusReview",
    tags=["reviews"],
)
def create_review(body: StatusReviewCreate, current: Member, db: Db) -> StatusReviewOut:
    target_seat = seat_of(db, body.member_id)
    if target_seat is None:
        raise ApiError(404, "That member isn't on a board.")
    if not is_reviewer(db, current.user, target_seat.group_id):
        raise ApiError(403, "You can't open reviews for this board.")
    if body.member_id == current.user.id:
        raise ApiError(403, "You can't review yourself.")
    t = db.execute(
        select(ReviewType).where(ReviewType.code == body.review_type_code, ReviewType.active)
    ).scalar_one_or_none()
    if t is None:
        raise ApiError(
            422,
            "Unknown review type.",
            fields={"review_type_code": "Choose an active review type."},
        )
    pending = db.execute(
        select(StatusReview).where(
            StatusReview.subject_user_id == body.member_id,
            StatusReview.group_id == target_seat.group_id,
            StatusReview.review_type_id == t.id,
            StatusReview.status == "pending",
        )
    ).scalar_one_or_none()
    if pending is not None:
        raise ApiError(409, "That review is already open.")
    review = StatusReview(
        group_id=target_seat.group_id,
        seat_index=target_seat.seat_index,
        subject_user_id=body.member_id,
        review_type_id=t.id,
        requested_by=current.user.id,
    )
    db.add(review)
    target_seat.status = "pending"
    db.flush()
    audit.record(
        db,
        actor=current.user.id,
        action="review.open",
        target_type="user",
        target_id=body.member_id,
        metadata={"type": t.code},
    )
    db.commit()
    db.refresh(review)
    return _review_out(db, review)


@router.post(
    "/status-reviews/{review_id}/decision",
    response_model=StatusReviewOut,
    operation_id="decideStatusReview",
    tags=["reviews"],
)
def decide_review(
    review_id: uuid.UUID, body: StatusReviewDecision, current: Member, db: Db
) -> StatusReviewOut:
    review = db.execute(
        select(StatusReview).where(StatusReview.id == review_id).with_for_update()
    ).scalar_one_or_none()
    if review is None or not is_reviewer(db, current.user, review.group_id):
        raise ApiError(404, "That review wasn't found.")
    if review.subject_user_id == current.user.id:
        raise ApiError(403, "You can't decide your own review.")
    if review.status != "pending":
        raise ApiError(409, "That review has already been decided.")
    if body.decision == "decline" and not body.reason:
        raise ApiError(
            422, "Give a reason for declining.", fields={"reason": "Give a reason for declining."}
        )
    t = db.get(ReviewType, review.review_type_id)
    assert t is not None
    review.status = "confirmed" if body.decision == "confirm" else "declined"
    review.decided_by = current.user.id
    review.decided_at = now()
    review.decision_reason = body.reason
    position = db.execute(
        select(GroupPosition).where(
            GroupPosition.group_id == review.group_id,
            GroupPosition.user_id == review.subject_user_id,
        )
    ).scalar_one_or_none()
    if position is not None:
        position.status = review.status
        # A confirmed Spark may be the last one the board was waiting for, and may
        # complete the two-person requirement for the member who invited them.
        if review.status == "confirmed":
            db.flush()
            maybe_advance_upline(db, review.subject_user_id, actor=current.user.id)
            maybe_auto_split(db, review.group_id, actor=current.user.id)
            maybe_offer_legend_upgrade(db, review.group_id)
    db.add(
        StatusEvent(
            subject_user_id=review.subject_user_id,
            event_type=f"review.{review.status}",
            old_status="pending",
            new_status=review.status,
            actor_user_id=current.user.id,
            reason=body.reason,
        )
    )
    reviewer_name = member_ref(current.user).display_name
    notify(
        db,
        review.subject_user_id,
        f"review.{review.status}",
        review=t.name,
        by=reviewer_name,
        reason=body.reason or "",
    )
    audit.record(
        db,
        actor=current.user.id,
        action=f"review.{body.decision}",
        target_type="user",
        target_id=review.subject_user_id,
        reason=body.reason,
        metadata={"type": t.code, "review": str(review.id)},
    )
    db.commit()
    return _review_out(db, review)


# ---------------------------------------------------------------- board split (PRD §10, §24)


@router.post(
    "/groups/{group_id}/split",
    response_model=BoardView,
    operation_id="splitBoard",
    tags=["groups"],
)
def split_board_route(group_id: uuid.UUID, current: Member, db: Db) -> BoardView:
    if current.user.role not in STAFF:
        raise ApiError(403, "This needs a moderator or administrator.")
    created = split_board(db, group_id, actor=current.user.id)
    db.commit()
    return board_view(db, created[0], current.user)


def _confirm_seat_on_group(
    db: Db, current: Member, group_id: uuid.UUID, seat_index: int
) -> BoardView:
    group = group_or_404(db, group_id)
    mine = seat_of(db, current.user.id, group_id)
    is_legend = mine is not None and mine.seat_index == 1
    if not is_legend:
        legend_pos = db.execute(
            select(GroupPosition).where(
                GroupPosition.group_id == group_id, GroupPosition.seat_index == 1
            )
        ).scalar_one_or_none()
        legend_user = (
            db.get(User, legend_pos.user_id)
            if legend_pos is not None and legend_pos.user_id is not None
            else None
        )
        staff_override = legend_user is not None and (
            (
                current.user.role in STAFF
                and (
                    legend_user.account_status == "suspended"
                    or legend_user.system_owned_at is not None
                )
            )
            or (
                current.user.role in ("administrator", "super_administrator")
                and is_managed_system_account(db, legend_user.id)
            )
        )
        if not staff_override:
            if mine is None:
                raise ApiError(404, "You're not on that board.", code="no_board")
            raise ApiError(403, "Only the Legend can confirm a seat.")
    position = db.execute(
        select(GroupPosition)
        .where(GroupPosition.group_id == group.id, GroupPosition.seat_index == seat_index)
        .with_for_update()
    ).scalar_one_or_none()
    if position is None or position.user_id is None:
        raise ApiError(404, "That seat is open, there is nobody to confirm.")
    if position.status == "confirmed":
        raise ApiError(409, "That seat is already confirmed.")

    # Guard Level 3 first gift: if this Spark's pending gift goes to RISE 20 System,
    # only the collector account or an administrator may confirm it.
    legend_pos_check = db.execute(
        select(GroupPosition).where(
            GroupPosition.group_id == group.id, GroupPosition.seat_index == 1
        )
    ).scalar_one_or_none()
    pending_gift = db.execute(
        select(Gift).where(
            Gift.group_id == group.id,
            Gift.giver_user_id == position.user_id,
            Gift.status == "pending",
        )
    ).scalar_one_or_none()
    if (
        pending_gift is not None
        and legend_pos_check is not None
        and legend_pos_check.user_id is not None
        and pending_gift.recipient_user_id != legend_pos_check.user_id
    ):
        allowed_system_confirmer = pending_gift.recipient_user_id == current.user.id or (
            current.user.role in ("administrator", "super_administrator")
            and is_managed_system_account(db, pending_gift.recipient_user_id)
        )
        if not allowed_system_confirmer:
            raise ApiError(
                403,
                "The first Level 3 gift goes to the RISE 20 System and must be confirmed by RISE 20.",
            )

    confirm_seat_and_sync_gift(db, group=group, position=position, actor=current.user.id)
    db.commit()
    if is_legend:
        updated = seat_of(db, current.user.id, group.id) or seat_of(db, current.user.id)
        target_group_id = updated.group_id if updated is not None else group.id
    else:
        target_group_id = group.id
    return board_view(db, group_or_404(db, target_group_id), current.user)


@router.post(
    "/groups/current/seats/{seat_index}/confirm",
    response_model=BoardView,
    operation_id="confirmSeat",
    tags=["groups"],
)
def confirm_seat_route(seat_index: int, current: Member, db: Db) -> BoardView:
    """The Legend confirms a pending member of their board from the seat itself."""
    active = seats_of(db, current.user.id)
    if not active:
        raise ApiError(404, "You're not on a board yet.", code="no_board")
    # If the member sits on multiple boards, pick the board where they are Legend.
    legend_seat = next((p for p in active if p.seat_index == 1), active[0])
    return _confirm_seat_on_group(db, current, legend_seat.group_id, seat_index)


@router.post(
    "/groups/{group_id}/seats/{seat_index}/confirm",
    response_model=BoardView,
    operation_id="confirmGroupSeat",
    tags=["groups"],
)
def confirm_group_seat_route(
    group_id: uuid.UUID, seat_index: int, current: Member, db: Db
) -> BoardView:
    """The Legend confirms a pending member on the specified board."""
    return _confirm_seat_on_group(db, current, group_id, seat_index)


# ---------------------------------------------------------------- Legend upgrade offers


def _upgrade_offer_out(db: Db, offer: BoardUpgradeOffer) -> BoardUpgradeOfferOut:
    from_group = db.get(CommunityGroup, offer.from_group_id)
    target_group = db.get(CommunityGroup, offer.target_group_id)
    assert target_group is not None
    return BoardUpgradeOfferOut(
        id=offer.id,
        from_board_name=from_group.name if from_group is not None else "previous board",
        target_board=group_ref(db, target_group),
        status=offer.status,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
        created_at=offer.created_at,
        expires_at=offer.expires_at,
        decided_at=offer.decided_at,
    )


@router.get(
    "/board-upgrades/pending",
    response_model=PendingBoardUpgrade,
    operation_id="getPendingBoardUpgrade",
    tags=["groups"],
)
def get_pending_upgrade_route(current: Member, db: Db) -> PendingBoardUpgrade:
    offer = pending_upgrade_offer(db, current.user.id)
    return PendingBoardUpgrade(offer=_upgrade_offer_out(db, offer) if offer is not None else None)


@router.post(
    "/board-upgrades/{offer_id}/decision",
    response_model=BoardUpgradeOfferOut,
    operation_id="decideBoardUpgrade",
    tags=["groups"],
)
def decide_upgrade_route(
    offer_id: uuid.UUID, body: BoardUpgradeDecision, current: Member, db: Db
) -> BoardUpgradeOfferOut:
    offer = decide_upgrade_offer(db, offer_id, decision=body.decision, actor=current.user.id)
    db.commit()
    db.refresh(offer)
    return _upgrade_offer_out(db, offer)


# ---------------------------------------------------------------- gifts (brief §7)


def _gift_out(db: Db, g: Gift) -> GiftOut:
    users = users_by_id(db, {g.giver_user_id, g.recipient_user_id})
    group = db.get(CommunityGroup, g.group_id)
    assert group is not None
    return GiftOut(
        id=g.id,
        group=group_ref(db, group),
        giver=member_ref(users[g.giver_user_id]),
        recipient=member_ref(users[g.recipient_user_id]),
        amount=g.amount,
        status=g.status,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
        created_at=g.created_at,
        confirmed_at=g.confirmed_at,
        disputed_at=g.disputed_at,
        dispute_reason=g.dispute_reason,
        resolved_at=g.resolved_at,
        resolution_note=g.resolution_note,
    )


@router.get("/gifts/config", response_model=GiftConfig, operation_id="giftConfig", tags=["gifts"])
def gift_config_route(current: Member, db: Db) -> GiftConfig:
    return GiftConfig(
        entry_amounts=entry_amounts(db),
        gift_payment_hours=gift_payment_hours(db),
        advancement_hours=advancement_hours(db),
    )


@router.get("/gifts", response_model=GiftPage, operation_id="listGifts", tags=["gifts"])
def list_gifts(current: Member, db: Db, q: Annotated[GiftQuery, Query()]) -> GiftPage:
    stmt = select(Gift)
    if current.user.role not in STAFF:
        # Members only ever see gifts on boards they sit on.
        my_group_ids = [p.group_id for p in seats_of(db, current.user.id)]
        if not my_group_ids:
            return GiftPage(items=[], next_cursor=None)
        stmt = stmt.where(Gift.group_id.in_(my_group_ids))
    if q.group_id:
        stmt = stmt.where(Gift.group_id == q.group_id)
    if q.status:
        stmt = stmt.where(Gift.status == q.status)
    after = decode_cursor(q.cursor)
    if after:
        stmt = stmt.where(
            or_(
                Gift.created_at < after[0],
                and_(Gift.created_at == after[0], Gift.id < after[1]),
            )
        )
    rows = list(
        db.execute(
            stmt.order_by(Gift.created_at.desc(), Gift.id.desc()).limit(q.limit + 1)
        ).scalars()
    )
    more = len(rows) > q.limit
    rows = rows[: q.limit]
    return GiftPage(
        items=[_gift_out(db, g) for g in rows],
        next_cursor=encode_cursor(rows[-1].created_at, rows[-1].id) if more and rows else None,
    )


@router.post(
    "/gifts", status_code=201, response_model=GiftOut, operation_id="createGift", tags=["gifts"]
)
def create_gift_route(body: GiftCreate, current: Member, db: Db) -> GiftOut:
    gift = create_gift(
        db, group_id=body.group_id, giver_user_id=current.user.id, actor=current.user.id
    )
    db.commit()
    db.refresh(gift)
    return _gift_out(db, gift)


@router.post(
    "/gifts/{gift_id}/remind",
    response_model=GiftOut,
    operation_id="remindGift",
    tags=["gifts"],
)
def remind_gift_route(gift_id: uuid.UUID, current: Member, db: Db) -> GiftOut:
    gift = remind_gift(db, gift_id, current.user.id)
    db.commit()
    db.refresh(gift)
    return _gift_out(db, gift)


@router.post(
    "/gifts/{gift_id}/confirm",
    response_model=GiftOut,
    operation_id="confirmGift",
    tags=["gifts"],
)
def confirm_gift_route(gift_id: uuid.UUID, current: Member, db: Db) -> GiftOut:
    gift = confirm_gift(db, gift_id, current.user.id)
    db.commit()
    db.refresh(gift)
    return _gift_out(db, gift)


@router.post(
    "/gifts/{gift_id}/dispute",
    response_model=GiftOut,
    operation_id="disputeGift",
    tags=["gifts"],
)
def dispute_gift_route(gift_id: uuid.UUID, body: GiftDispute, current: Member, db: Db) -> GiftOut:
    gift = dispute_gift(db, gift_id, reason=body.reason, actor=current.user.id)
    db.commit()
    db.refresh(gift)
    return _gift_out(db, gift)


@router.post(
    "/gifts/{gift_id}/resolve",
    response_model=GiftOut,
    operation_id="resolveGift",
    tags=["gifts"],
)
def resolve_gift_route(gift_id: uuid.UUID, body: GiftResolve, current: Member, db: Db) -> GiftOut:
    if current.user.role not in STAFF:
        raise ApiError(403, "This needs a moderator or administrator.")
    gift = resolve_gift(db, gift_id, note=body.note, actor=current.user.id)
    db.commit()
    db.refresh(gift)
    return _gift_out(db, gift)
