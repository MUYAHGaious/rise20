"""Boards, seats, member cards and the rules for who may see what (PRD §7, §8, §10)."""

import uuid
from typing import Final, cast

from sqlalchemy import case, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import audit
from app.db.models import (
    ChatChannel,
    CommunityGroup,
    CommunityLevel,
    GroupPosition,
    GroupReviewer,
    ProfilePrivacy,
    ReviewType,
    StatusEvent,
    StatusReview,
    User,
    UserContact,
)
from app.domain.board import seat
from app.domain.initials import initials
from app.errors import ApiError
from app.modules.common import avatar_url, group_ref, member_ref, users_by_id
from app.modules.notifications.service import notify
from app.schemas.board import (
    BoardView,
    MemberCard,
    MemberContact,
    PublicBoardView,
    PublicSeatView,
    SeatReview,
    SeatView,
    SystemRecipientOut,
)
from app.schemas.common import MemberRef
from app.security.crypto import decrypt
from app.security.phones import display_phone, whatsapp_url
from app.security.sessions import STAFF, now

ROLE_LABEL: Final = {"legend": "Legend", "guide": "Guide", "builder": "Builder", "spark": "Spark"}
STATUS_LABEL: Final = {
    "open": "Open position",
    "pending": "Pending",
    "confirmed": "Confirmed",
    "declined": "Declined",
}

# ---------------------------------------------------------------- lookups


def seats_of(db: Session, user_id: uuid.UUID, *, active_only: bool = True) -> list[GroupPosition]:
    """All seats held by a member, ordered highest level first."""
    stmt = (
        select(GroupPosition)
        .join(CommunityGroup, CommunityGroup.id == GroupPosition.group_id)
        .join(CommunityLevel, CommunityLevel.id == CommunityGroup.level_id)
        .where(GroupPosition.user_id == user_id)
    )
    if active_only:
        stmt = stmt.where(CommunityGroup.status == "active")
    return list(
        db.execute(
            stmt.order_by(CommunityLevel.sort_order.desc(), GroupPosition.assigned_at.desc())
        ).scalars()
    )


def seat_of(
    db: Session, user_id: uuid.UUID, group_id: uuid.UUID | None = None
) -> GroupPosition | None:
    if group_id is not None:
        return db.execute(
            select(GroupPosition).where(
                GroupPosition.group_id == group_id, GroupPosition.user_id == user_id
            )
        ).scalar_one_or_none()
    active = seats_of(db, user_id, active_only=True)
    if active:
        return active[0]
    all_positions = seats_of(db, user_id, active_only=False)
    return all_positions[0] if all_positions else None


def group_or_404(db: Session, group_id: uuid.UUID) -> CommunityGroup:
    group = db.get(CommunityGroup, group_id)
    if group is None:
        raise ApiError(404, "That board wasn't found.")
    return group


def is_reviewer(db: Session, user: User, group_id: uuid.UUID) -> bool:
    if user.role in STAFF:
        return True
    return db.get(GroupReviewer, (group_id, user.id)) is not None


def can_view_group(db: Session, viewer: User, group_id: uuid.UUID) -> bool:
    """Members of the board, its authorised reviewers, and staff."""
    if viewer.role in STAFF:
        return True
    if seat_of(db, viewer.id, group_id) is not None:
        return True
    return db.get(GroupReviewer, (group_id, viewer.id)) is not None


def require_view(db: Session, viewer: User, group_id: uuid.UUID) -> CommunityGroup:
    group = group_or_404(db, group_id)
    if not can_view_group(db, viewer, group_id):
        # 404, not 403, so a member cannot probe which boards exist.
        raise ApiError(404, "That board wasn't found.")
    return group


# ---------------------------------------------------------------- board view


def _latest_reviews(db: Session, group_id: uuid.UUID) -> dict[uuid.UUID, StatusReview]:
    """The most relevant review per member on this board: a pending one, else the latest decision."""
    rows = db.execute(
        select(StatusReview)
        .where(StatusReview.group_id == group_id)
        .order_by(StatusReview.created_at)
    ).scalars()
    latest: dict[uuid.UUID, StatusReview] = {}
    for r in rows:
        current = latest.get(r.subject_user_id)
        if current is None or current.status != "pending" or r.status == "pending":
            latest[r.subject_user_id] = r
    return latest


def _snapshot_occupant(group: CommunityGroup, seat_index: int) -> MemberRef | None:
    """Return a frozen display occupant for a seat whose side already split off."""
    if group.status != "active":
        return None
    if seat_index in (2, 4, 5, 8, 9, 10, 11):
        snapshot = group.left_split_snapshot
    elif seat_index in (3, 6, 7, 12, 13, 14, 15):
        snapshot = group.right_split_snapshot
    else:
        return None
    if not isinstance(snapshot, dict):
        return None
    raw = snapshot.get(str(seat_index))
    if not isinstance(raw, dict):
        return None
    entry = cast(dict[str, object], raw)
    member_id = entry.get("member_id")
    display_name = entry.get("display_name")
    user_initials = entry.get("initials")
    if (
        not isinstance(member_id, str)
        or not isinstance(display_name, str)
        or not isinstance(user_initials, str)
    ):
        return None
    return MemberRef(
        member_id=uuid.UUID(member_id),
        display_name=display_name,
        initials=user_initials,
    )


def seat_label_for_ref(
    index: int, ref: MemberRef | None, status: str, review: SeatReview | None
) -> str:
    s = seat(index)
    where = (
        "Legend"
        if s.branch == "centre"
        else f"{s.branch.title()} branch, {ROLE_LABEL[s.role]} {s.position} of {s.of}"
    )
    if ref is None:
        return f"{where}: {STATUS_LABEL['open']}"
    parts = ref.display_name.split()
    short = f"{parts[0]} {parts[-1][0]}." if len(parts) > 1 else ref.display_name
    state = f"{review.type_name}: {review.status}" if review else STATUS_LABEL[status]
    return f"{where}: {short} ({ref.initials}), {state}"


def seat_label(index: int, occupant: User | None, status: str, review: SeatReview | None) -> str:
    return seat_label_for_ref(
        index, member_ref(occupant) if occupant is not None else None, status, review
    )


def board_view(db: Session, group: CommunityGroup, viewer: User) -> BoardView:
    from app.modules.board.gifting import (
        board_platform_first_gift_state,
        get_or_create_platform_collector,
        get_platform_collector_id,
    )

    positions = list(
        db.execute(
            select(GroupPosition)
            .where(GroupPosition.group_id == group.id)
            .order_by(GroupPosition.seat_index)
        ).scalars()
    )
    users = users_by_id(db, {p.user_id for p in positions if p.user_id})
    reviews = _latest_reviews(db, group.id)
    types = {t.id: t for t in db.execute(select(ReviewType)).scalars()}

    needs_platform, platform_confirmed, active_platform = board_platform_first_gift_state(db, group)
    system_recipient: SystemRecipientOut | None = None
    swap_seat1_to: MemberRef | None = None
    legend_pos = next((p for p in positions if p.seat_index == 1), None)
    real_legend_id = legend_pos.user_id if legend_pos is not None else None
    if needs_platform and not platform_confirmed:
        had_collector = get_platform_collector_id(db) is not None
        collector = get_or_create_platform_collector(db)
        if not had_collector:
            db.commit()
        collector_ref = member_ref(collector)
        system_recipient = SystemRecipientOut(
            collector=collector_ref,
            status="pending" if active_platform is not None else "open",
            giver_member_id=active_platform.giver_user_id if active_platform is not None else None,
        )
        should_swap = viewer.id != real_legend_id and (
            active_platform is None or active_platform.giver_user_id == viewer.id
        )
        if should_swap:
            swap_seat1_to = collector_ref

    seats: list[SeatView] = []
    mine: int | None = None
    for p in positions:
        s = seat(p.seat_index)
        occupant = users.get(p.user_id) if p.user_id else None
        review = None
        if p.seat_index == 1 and swap_seat1_to is not None:
            ref: MemberRef | None = swap_seat1_to
            status = "confirmed"
        elif occupant is not None:
            ref = member_ref(occupant)
            status = p.status
            if occupant.id in reviews:
                r = reviews[occupant.id]
                review = SeatReview(type_name=types[r.review_type_id].name, status=r.status)  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
            if occupant.id == viewer.id:
                mine = p.seat_index
        else:
            ref = _snapshot_occupant(group, p.seat_index)
            status = "confirmed" if ref is not None else p.status
        seats.append(
            SeatView(
                index=p.seat_index,
                role=s.role,
                branch=s.branch,
                tier=s.tier,
                position=s.position,
                of=s.of,
                status=status,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
                occupant=ref,
                review=review,
                accessible_label=seat_label_for_ref(p.seat_index, ref, status, review),
            )
        )
    return BoardView(
        group=group_ref(db, group),
        seats=seats,
        my_seat_index=mine,
        system_recipient=system_recipient,
    )


def public_board(db: Session, group: CommunityGroup) -> PublicBoardView:
    """The board for a share link: what any visitor may see, with no session.

    Only the minimum projection (display name and initials) is exposed;
    contact details and reviews never leave the member views.
    """
    positions = list(
        db.execute(
            select(GroupPosition)
            .where(GroupPosition.group_id == group.id)
            .order_by(GroupPosition.seat_index)
        ).scalars()
    )
    users = users_by_id(db, {p.user_id for p in positions if p.user_id})
    seats: list[PublicSeatView] = []
    filled = confirmed = 0
    for p in positions:
        s = seat(p.seat_index)
        occupant = users.get(p.user_id) if p.user_id else None
        if occupant is not None:
            ref: MemberRef | None = member_ref(occupant)
            status = p.status
        else:
            ref = _snapshot_occupant(group, p.seat_index)
            status = "confirmed" if ref is not None else p.status
        if ref is not None:
            filled += 1
            if status == "confirmed":
                confirmed += 1
        seats.append(
            PublicSeatView(
                index=p.seat_index,
                role=s.role,
                branch=s.branch,
                tier=s.tier,
                position=s.position,
                of=s.of,
                status=status,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
                occupant=ref,
                accessible_label=seat_label_for_ref(p.seat_index, ref, status, None),
            )
        )
    return PublicBoardView(
        group=group_ref(db, group), seats=seats, filled=filled, confirmed=confirmed
    )


# ---------------------------------------------------------------- member card


def _visible(
    setting: str, *, viewer_is_target: bool, same_group: bool, legend_link: bool = False
) -> bool:
    """`private`: only the member; `group`: their board; `members`: any member who can open the card.

    `legend_link` overrides `private` between the Legend and a member of the
    Legend's board, both ways: the Legend must be able to reach everyone on
    their board, and members must be able to reach their Legend.
    """
    if viewer_is_target or legend_link:
        return True
    return setting == "members" or (setting == "group" and same_group)


def member_card(db: Session, viewer: User, target_id: uuid.UUID) -> MemberCard:
    """The one place another member's contact details are read (PRD §7.2)."""
    target = db.get(User, target_id)
    if target is None or target.account_status != "active":
        raise ApiError(404, "That member wasn't found.")
    target_seats = seats_of(db, target.id)
    viewer_seats = seats_of(db, viewer.id)
    viewer_by_group = {p.group_id: p for p in viewer_seats}
    shared_pairs = [
        (viewer_by_group[p.group_id], p) for p in target_seats if p.group_id in viewer_by_group
    ]
    same_group = bool(shared_pairs)
    target_seat = (
        shared_pairs[0][1] if shared_pairs else (target_seats[0] if target_seats else None)
    )
    privacy = db.get(ProfilePrivacy, target.id) or ProfilePrivacy(
        phone_visibility="private",
        whatsapp_visibility="private",
        email_visibility="private",
        country_visibility="private",
        directory_listed=False,
    )
    itself = viewer.id == target.id
    # The Legend and any member of the Legend's board may always reach each other.
    legend_link = any(vs.seat_index == 1 or ts.seat_index == 1 for vs, ts in shared_pairs)
    allowed = itself or same_group or viewer.role in STAFF or privacy.directory_listed
    if not allowed:
        allowed = any(can_view_group(db, viewer, p.group_id) for p in target_seats)
    if not allowed:
        from app.modules.board.gifting import (
            board_platform_first_gift_state,
            get_platform_collector_id,
        )

        if target.id == get_platform_collector_id(db):
            for vs in viewer_seats:
                vg = db.get(CommunityGroup, vs.group_id)
                if vg is None or vg.status != "active":
                    continue
                needs, confirmed, _active = board_platform_first_gift_state(db, vg)
                if needs and not confirmed:
                    allowed = True
                    legend_link = True
                    break
    if not allowed:
        raise ApiError(404, "That member wasn't found.")

    contact_row = db.get(UserContact, target.id)
    contact = MemberContact()
    if contact_row is not None:
        phone = decrypt(contact_row.phone_ciphertext)
        whatsapp = decrypt(contact_row.whatsapp_ciphertext)
        if phone and _visible(
            privacy.phone_visibility,
            viewer_is_target=itself,
            same_group=same_group,
            legend_link=legend_link,
        ):
            contact.phone = display_phone(phone)
        if whatsapp and _visible(
            privacy.whatsapp_visibility,
            viewer_is_target=itself,
            same_group=same_group,
            legend_link=legend_link,
        ):
            contact.whatsapp_url = whatsapp_url(whatsapp)
    if _visible(
        privacy.email_visibility,
        viewer_is_target=itself,
        same_group=same_group,
        legend_link=legend_link,
    ):
        contact.email = target.email

    group = db.get(CommunityGroup, target_seat.group_id) if target_seat else None
    level = db.get(CommunityLevel, target.current_level_id) if target.current_level_id else None
    return MemberCard(
        member_id=target.id,
        display_name=target.display_name,
        username=target.username,
        initials=initials(target.display_name),
        avatar_url=avatar_url(target),
        role=seat(target_seat.seat_index).role if target_seat else None,
        level={"code": level.code, "display_name": level.display_name} if level else None,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
        group=group_ref(db, group) if group else None,
        seat_status=target_seat.status if target_seat else None,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
        country=target.country
        if _visible(privacy.country_visibility, viewer_is_target=itself, same_group=same_group)
        else None,
        contact=contact,
    )


# ---------------------------------------------------------------- groups and seats


def create_group(
    db: Session, *, name: str, level_code: str, actor: uuid.UUID | None, reason: str
) -> CommunityGroup:
    level = db.execute(
        select(CommunityLevel).where(CommunityLevel.code == level_code)
    ).scalar_one_or_none()
    if level is None:
        raise ApiError(
            422, "Unknown level.", fields={"level_code": "Choose one of the five levels."}
        )
    group = CommunityGroup(level_id=level.id, name=name, created_by=actor)
    db.add(group)
    db.flush()
    for index in range(1, 16):
        db.add(GroupPosition(group_id=group.id, seat_index=index))
    db.add(ChatChannel(group_id=group.id, name=f"{name} chat"))
    audit.record(
        db,
        actor=actor,
        action="group.create",
        target_type="group",
        target_id=group.id,
        reason=reason,
        metadata={"level": level.code},
    )
    return group


def apply_assignment(
    db: Session,
    *,
    group_id: uuid.UUID,
    seat_index: int,
    user_id: uuid.UUID | None,
    actor: uuid.UUID | None,
    approver: uuid.UUID | None,
    reason: str,
) -> None:
    """Seat a member on an open seat, or vacate a seat. Only called after second-person approval
    (or by the seed script). Never triggered by invitations or reviews (PRD §10, §12)."""
    position = db.execute(
        select(GroupPosition)
        .where(GroupPosition.group_id == group_id, GroupPosition.seat_index == seat_index)
        .with_for_update()
    ).scalar_one_or_none()
    if position is None:
        raise ApiError(404, "That seat wasn't found.")
    group = db.get(CommunityGroup, group_id)
    assert group is not None
    if user_id is None:
        if position.user_id is None:
            raise ApiError(409, "That seat is already open.")
        previous = position.user_id
        position.user_id = None
        position.status = "open"
        position.assigned_at = None
        db.add(
            StatusEvent(
                subject_user_id=previous,
                event_type="seat.vacated",
                old_status=str(seat_index),
                new_status=None,
                actor_user_id=actor,
                reason=reason,
            )
        )
        notify(db, previous, "group.vacated", board=group.name)
        audit.record(
            db,
            actor=actor,
            approver=approver,
            action="seat.vacate",
            target_type="group",
            target_id=group_id,
            reason=reason,
            metadata={"seat": seat_index, "member": str(previous)},
        )
        return
    if position.user_id is not None:
        raise ApiError(409, "That seat is already taken.")
    member = db.get(User, user_id)
    if member is None or member.account_status != "active":
        raise ApiError(
            422, "That member can't be seated.", fields={"member_id": "Choose an active member."}
        )
    position.user_id = user_id
    position.status = "pending"
    position.assigned_at = now()
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ApiError(
            409, "That member already has a seat on this board. Vacate it first."
        ) from exc
    db.add(
        StatusEvent(
            subject_user_id=user_id,
            event_type="seat.assigned",
            old_status=None,
            new_status=str(seat_index),
            actor_user_id=actor,
            reason=reason,
        )
    )
    notify(db, user_id, "group.assigned", board=group.name, role=ROLE_LABEL[seat(seat_index).role])
    audit.record(
        db,
        actor=actor,
        approver=approver,
        action="seat.assign",
        target_type="group",
        target_id=group_id,
        reason=reason,
        metadata={"seat": seat_index, "member": str(user_id)},
    )


def open_join_seat(
    db: Session,
    group_id: uuid.UUID,
    branch: str | None = None,
    *,
    exclude_branches: set[str] | None = None,
) -> int | None:
    """The seat a newcomer takes: an open Spark seat on the branch they follow
    (their inviter's side), then the other branch's Sparks, then open Builder
    seats the same way. `branch` is "left"/"right", or None for no preference.
    Branches already split off the board are excluded via `exclude_branches`.

    Branches by index: Sparks 8-11 left and 12-15 right; Builders 4-5 left and 6-7 right.
    """
    excluded_seats: list[int] = []
    if exclude_branches:
        if "left" in exclude_branches:
            excluded_seats.extend([4, 5, 8, 9, 10, 11])
        if "right" in exclude_branches:
            excluded_seats.extend([6, 7, 12, 13, 14, 15])
    stmt = select(GroupPosition.seat_index).where(
        GroupPosition.group_id == group_id,
        GroupPosition.user_id.is_(None),
        GroupPosition.seat_index >= 4,
    )
    if excluded_seats:
        stmt = stmt.where(GroupPosition.seat_index.not_in(excluded_seats))
    rows = db.execute(
        stmt.order_by(
            case((GroupPosition.seat_index >= 8, 0), else_=1),  # Sparks before Builders
            case(
                (GroupPosition.seat_index.in_([8, 9, 10, 11, 4, 5]), 0 if branch != "right" else 1),
                else_=1 if branch != "right" else 0,
            ),  # the inviter's branch first
            GroupPosition.seat_index,
        )
    ).scalars()
    return next(iter(rows), None)


def auto_seat(db: Session, user: User, *, actor: uuid.UUID | None = None) -> bool:
    """Seat a newly confirmed member on a board without staff action.

    An invited member joins the board of the member who invited them (their
    upline), on the upline's side of the board: Sparks first, then Builders;
    when the upline's branch is full the other branch takes them. Any branch
    that has already split off the board is skipped so newcomers fill the
    remaining active side. A member with no upline, or whose upline sits on no
    active board with room, stays unseated for staff to place. Returns True when
    the member was seated; nobody is ever seated twice.
    """
    already = db.execute(
        select(GroupPosition.id).where(GroupPosition.user_id == user.id).limit(1)
    ).scalar_one_or_none()
    if already is not None or user.upline_user_id is None:
        return False
    upline_rows = db.execute(
        select(
            GroupPosition.group_id,
            GroupPosition.seat_index,
            CommunityGroup.left_split_at,
            CommunityGroup.right_split_at,
            CommunityGroup.level_id,
        )
        .join(CommunityGroup, CommunityGroup.id == GroupPosition.group_id)
        .join(CommunityLevel, CommunityLevel.id == CommunityGroup.level_id)
        .where(
            GroupPosition.user_id == user.upline_user_id,
            CommunityGroup.status == "active",
        )
        .order_by(CommunityLevel.sort_order.asc(), GroupPosition.assigned_at.asc())
    ).all()
    if not upline_rows:
        return False
    # Prefer the upline's board matching the newcomer's level (e.g. GENESIS),
    # otherwise fall back to the upline's lowest-level active board.
    upline_row = next(
        (
            r
            for r in upline_rows
            if user.current_level_id is not None and r[4] == user.current_level_id
        ),
        upline_rows[0],
    )
    group_id, upline_seat_index, left_split_at, right_split_at, _level_id = upline_row
    closed_branches: set[str] = set()
    if left_split_at is not None:
        closed_branches.add("left")
    if right_split_at is not None:
        closed_branches.add("right")
    branch = seat(upline_seat_index).branch if upline_seat_index != 1 else None
    seat_index = open_join_seat(db, group_id, branch, exclude_branches=closed_branches)
    if seat_index is None:
        return False  # upline's board is full: staff places the member
    apply_assignment(
        db,
        group_id=group_id,
        seat_index=seat_index,
        user_id=user.id,
        actor=actor,
        approver=None,
        reason="automatic placement on confirmation",
    )
    from app.modules.board.gifting import maybe_auto_split

    db.flush()
    maybe_auto_split(db, group_id, actor=actor)
    return True
