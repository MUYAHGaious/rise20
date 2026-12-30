"""Board split mechanics and the gift ledger.

The board is a 15-seat structure (see `app.domain.board`) with two independent
7-seat branches (left and right) under a shared Legend (seat 1). As soon as
either side is full (and for auto-split, all 4 Sparks on that side are
confirmed), that side splits into a new board at the **same level** without
waiting for the other side: Guide -> Legend (seat 1), Builders -> Guides
(seats 2-3), Sparks -> Builders (seats 4-7), with Spark seats 8-15 open.
Advancing to the next level (e.g. GENESIS -> IGNITE) never happens through a
split: once 4+ Sparks have gifted/confirmed a Legend, the Legend unlocks a
**separate** next-level board via a compulsory upgrade invitation. Once both
sides have split and no seats remain occupied, the original board is archived.
At APEX, the final board, a full board is completed instead of split (brief §12).

Gifts are tracked separately from progression (brief §7): a Spark records a
gift to the Legend, the Legend confirms receipt, either party may dispute, and
staff resolve disputes. Amounts are integer cents from the configured entry
amounts; the platform records gifts, it does not move money.
"""

import secrets
import uuid
from datetime import timedelta
from typing import Final, Literal, cast

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session

from app import audit
from app.db.models import (
    AppConfig,
    AuditLog,
    BoardUpgradeOffer,
    CommunityGroup,
    CommunityLevel,
    Gift,
    GroupPosition,
    Notification,
    ProfilePrivacy,
    StatusEvent,
    User,
)
from app.domain.board import seat
from app.errors import ApiError
from app.modules.board.service import ROLE_LABEL, create_group, group_or_404
from app.modules.common import member_ref, users_by_id
from app.modules.notifications.service import notify
from app.security.passwords import hash_password
from app.security.sessions import STAFF, now, revoke_all

# The four progression stages, in order (gifting-board brief §4).
STAGES: Final = ("spark", "builder", "guide", "legend")

type SplitBranch = Literal["left", "right"]

# Seat index ranges per role on a 15-seat board (1-based).
LEGEND_SEATS: Final = (1,)
GUIDE_SEATS: Final = (2, 3)
BUILDER_SEATS: Final = (4, 5, 6, 7)
SPARK_SEATS: Final = (8, 9, 10, 11, 12, 13, 14, 15)

# Branch seat layouts and promotion mapping (old seat -> new seat on successor board).
LEFT_BRANCH_SEATS: Final = (2, 4, 5, 8, 9, 10, 11)
RIGHT_BRANCH_SEATS: Final = (3, 6, 7, 12, 13, 14, 15)
LEFT_SPARK_SEATS: Final = (8, 9, 10, 11)
RIGHT_SPARK_SEATS: Final = (12, 13, 14, 15)
LEFT_INNER_SEATS: Final = (2, 4, 5)
RIGHT_INNER_SEATS: Final = (3, 6, 7)
BRANCH_SEATS: Final[dict[SplitBranch, tuple[int, ...]]] = {
    "left": LEFT_BRANCH_SEATS,
    "right": RIGHT_BRANCH_SEATS,
}
BRANCH_SPARK_SEATS: Final[dict[SplitBranch, tuple[int, ...]]] = {
    "left": LEFT_SPARK_SEATS,
    "right": RIGHT_SPARK_SEATS,
}
BRANCH_PROMOTION: Final[dict[SplitBranch, tuple[tuple[int, int], ...]]] = {
    "left": ((2, 1), (4, 2), (5, 3), (8, 4), (9, 5), (10, 6), (11, 7)),
    "right": ((3, 1), (6, 2), (7, 3), (12, 4), (13, 5), (14, 6), (15, 7)),
}


# ---------------------------------------------------------------- configuration


def _config_int(db: Session, key: str, default: int) -> int:
    row = db.get(AppConfig, key)
    value = row.value if row is not None else None
    return value if isinstance(value, int) else default


def entry_amounts(db: Session) -> dict[str, int]:
    """All configured entry amounts, in cents (gifting-board brief §6)."""
    row = db.get(AppConfig, "gifting.entry_amounts")
    raw = row.value if row is not None else None
    if not isinstance(raw, dict):
        return {}
    return {str(k): v for k, v in cast(dict[object, object], raw).items() if isinstance(v, int)}


def entry_amount(db: Session, level_code: str) -> int:
    """The entry amount for a level, in cents (gifting-board brief §6)."""
    amount = entry_amounts(db).get(level_code)
    if not isinstance(amount, int) or amount <= 0:
        raise ApiError(422, "This level has no entry amount configured.")
    return amount


def gift_payment_hours(db: Session) -> int:
    """Hours a new Spark has for their first gift action (brief §8)."""
    return _config_int(db, "timers.gift_payment_hours", 24)


def advancement_hours(db: Session) -> int:
    """Hours to advance after the fourth gift (brief §8)."""
    return _config_int(db, "timers.advancement_hours", 1)


def upgrade_join_hours(db: Session) -> int:
    """Hours a Legend has to join the unlocked next board before system takeover."""
    return _config_int(db, "timers.upgrade_join_hours", 24)


# ---------------------------------------------------------------- two-person progression


def confirmed_downline_count(db: Session, user_id: uuid.UUID) -> int:
    """How many members this one invited have a confirmed seat (brief §4)."""
    return db.execute(
        select(func.count())
        .select_from(GroupPosition)
        .join(User, User.id == GroupPosition.user_id)
        .where(User.upline_user_id == user_id, GroupPosition.status == "confirmed")
    ).scalar_one()


def maybe_advance_upline(db: Session, member_id: uuid.UUID, *, actor: uuid.UUID) -> bool:
    """Advance the upline once two of the people they invited are confirmed.

    When a member's seat becomes confirmed, their upline may have reached the
    two-person requirement. If the upline's own seat is still pending, it is
    confirmed automatically. Returns True when that happened.
    """
    member = db.get(User, member_id)
    if member is None or member.upline_user_id is None:
        return False
    upline_id = member.upline_user_id
    if confirmed_downline_count(db, upline_id) < 2:
        return False
    upline_positions = list(
        db.execute(
            select(GroupPosition).where(
                GroupPosition.user_id == upline_id, GroupPosition.status == "pending"
            )
        ).scalars()
    )
    if not upline_positions:
        return False
    for upline_position in upline_positions:
        upline_position.status = "confirmed"
    db.add(
        StatusEvent(
            subject_user_id=upline_id,
            event_type="seat.auto_confirmed",
            old_status="pending",
            new_status="confirmed",
            actor_user_id=actor,
            reason="Two invited members confirmed (brief §4)",
        )
    )
    notify(db, upline_id, "review.confirmed", review="two-person progression", by="RISE 20")
    db.flush()
    for upline_position in upline_positions:
        maybe_auto_split(db, upline_position.group_id, actor=actor)
        maybe_offer_legend_upgrade(db, upline_position.group_id)
    return True


# ---------------------------------------------------------------- gifts


def _gift_or_404(db: Session, gift_id: uuid.UUID) -> Gift:
    gift = db.get(Gift, gift_id)
    if gift is None:
        raise ApiError(404, "That gift wasn't found.")
    return gift


def _legend_of(db: Session, group_id: uuid.UUID) -> GroupPosition | None:
    return db.execute(
        select(GroupPosition).where(
            GroupPosition.group_id == group_id, GroupPosition.seat_index == 1
        )
    ).scalar_one_or_none()


def platform_first_gift_levels(db: Session) -> set[str]:
    """Level codes where Gift #1 on a real-Legend board goes to RISE 20 System."""
    row = db.get(AppConfig, "gifting.platform_first_gift_levels")
    raw = row.value if row is not None else None
    if isinstance(raw, list):
        return {str(code).upper() for code in cast(list[object], raw)}
    return {"ASCEND"}


def get_platform_collector_id(db: Session) -> uuid.UUID | None:
    """Return the configured RISE 20 System collector user ID without creating it."""
    row = db.get(AppConfig, "gifting.system_collector_user_id")
    raw = row.value if row is not None else None
    if isinstance(raw, str):
        try:
            return uuid.UUID(raw)
        except ValueError:
            return None
    return None


def get_or_create_platform_collector(db: Session) -> User:
    """Return the single RISE 20 System collector account, creating it once if missing."""
    existing_id = get_platform_collector_id(db)
    if existing_id is not None:
        existing = db.get(User, existing_id)
        if existing is not None and existing.account_status == "active":
            return existing

    ascend_level = db.execute(
        select(CommunityLevel).where(CommunityLevel.code == "ASCEND")
    ).scalar_one_or_none()
    username = "rise20_system"
    email = "system.collector@rise-20.com"
    if (
        db.execute(
            select(User.id)
            .where(or_(func.lower(User.username) == username, func.lower(User.email) == email))
            .limit(1)
        ).first()
        is not None
    ):
        tag = secrets.token_hex(3)
        username = f"rise20_system_{tag}"
        email = f"system.collector.{tag}@rise-20.com"

    user = User(
        username=username,
        display_name="RISE 20 System",
        email=email,
        country="CM",
        password_hash=hash_password(secrets.token_urlsafe(24)),
        role="member",
        account_status="active",
        email_verified_at=now(),
        current_level_id=ascend_level.id if ascend_level is not None else None,
    )
    db.add(user)
    db.flush()
    db.add(ProfilePrivacy(user_id=user.id))

    cfg = db.get(AppConfig, "gifting.system_collector_user_id")
    if cfg is None:
        db.add(AppConfig(key="gifting.system_collector_user_id", value=str(user.id)))
    else:
        cfg.value = str(user.id)

    audit.record(
        db,
        actor=None,
        action="member.create",
        target_type="user",
        target_id=user.id,
        reason="Auto-created RISE 20 Level 3 system collector account",
        metadata={"platform_collector": True},
    )
    admin_ids = list(
        db.execute(
            select(User.id).where(
                User.role.in_(("administrator", "super_administrator")),
                User.account_status == "active",
            )
        ).scalars()
    )
    for admin_id in admin_ids:
        notify(
            db,
            admin_id,
            "admin.system_legend_created",
            email=False,
            board="Level 3 (ASCEND) System Collector",
            level="ASCEND",
            member_name=user.display_name,
            member_id=str(user.id),
            group_id="",
        )
    db.flush()
    return user


def board_needs_platform_first_gift(db: Session, group: CommunityGroup) -> bool:
    """True on configured levels (default ASCEND) when Seat 1 holds a real member."""
    level = db.get(CommunityLevel, group.level_id)
    if level is None or level.code not in platform_first_gift_levels(db):
        return False
    legend = _legend_of(db, group.id)
    if legend is None or legend.user_id is None:
        return False
    return not is_managed_system_account(db, legend.user_id)


def board_platform_first_gift_state(
    db: Session, group: CommunityGroup
) -> tuple[bool, bool, Gift | None]:
    """Return `(needs_platform_gift, platform_gift_confirmed, active_platform_gift)`."""
    if not board_needs_platform_first_gift(db, group):
        return (False, False, None)
    legend = _legend_of(db, group.id)
    assert legend is not None
    assert legend.user_id is not None
    confirmed = (
        db.execute(
            select(Gift.id)
            .where(
                Gift.group_id == group.id,
                Gift.recipient_user_id != legend.user_id,
                Gift.status == "confirmed",
            )
            .limit(1)
        ).first()
        is not None
    )
    if confirmed:
        return (True, True, None)
    active = db.execute(
        select(Gift)
        .where(
            Gift.group_id == group.id,
            Gift.recipient_user_id != legend.user_id,
            Gift.status.in_(("pending", "disputed")),
        )
        .order_by(Gift.created_at)
        .limit(1)
    ).scalar_one_or_none()
    return (True, False, active)


def _notify_active_admins_gift(
    db: Session,
    *,
    group: CommunityGroup,
    giver: User,
    gift: Gift,
    exclude: set[uuid.UUID],
) -> None:
    admin_ids = list(
        db.execute(
            select(User.id).where(
                User.role.in_(("administrator", "super_administrator")),
                User.account_status == "active",
            )
        ).scalars()
    )
    for admin_id in admin_ids:
        if admin_id in exclude:
            continue
        notify(
            db,
            admin_id,
            "gift.pending",
            board=group.name,
            giver=giver.display_name,
            group_id=str(group.id),
            gift_id=str(gift.id),
        )


def create_gift(
    db: Session, *, group_id: uuid.UUID, giver_user_id: uuid.UUID, actor: uuid.UUID
) -> Gift:
    """Record a Spark's gift to the Legend (or RISE 20 System for Gift #1 on Level 3).

    The giver must be a Spark on this board. A Spark has one open gift per board;
    creating a second is refused.
    """
    group = group_or_404(db, group_id)
    level = db.get(CommunityLevel, group.level_id)
    assert level is not None
    giver = db.get(User, giver_user_id)
    if giver is None or giver.account_status != "active":
        raise ApiError(422, "That member can't send a gift.")
    giver_seat = db.execute(
        select(GroupPosition).where(
            GroupPosition.group_id == group_id, GroupPosition.user_id == giver_user_id
        )
    ).scalar_one_or_none()
    if giver_seat is None or seat(giver_seat.seat_index).role != "spark":
        raise ApiError(409, "Only a Spark on this board can send a gift.")
    legend = _legend_of(db, group_id)
    if legend is None or legend.user_id is None:
        raise ApiError(409, "This board has no Legend yet.")
    existing = db.execute(
        select(Gift).where(
            Gift.group_id == group_id,
            Gift.giver_user_id == giver_user_id,
            Gift.status.in_(("pending", "confirmed", "disputed")),
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ApiError(409, "This Spark already has a gift on this board.")

    needs_platform, platform_confirmed, active_platform = board_platform_first_gift_state(db, group)
    is_platform_gift = needs_platform and not platform_confirmed and active_platform is None
    if is_platform_gift:
        collector = get_or_create_platform_collector(db)
        recipient_id = collector.id
    else:
        recipient_id = legend.user_id

    amount = entry_amount(db, level.code)
    gift = Gift(
        group_id=group_id,
        giver_user_id=giver_user_id,
        recipient_user_id=recipient_id,
        amount=amount,
        status="pending",
    )
    db.add(gift)
    db.flush()
    audit.record(
        db,
        actor=actor,
        action="gift.create",
        target_type="gift",
        target_id=gift.id,
        reason="Spark records first gift to RISE 20 System"
        if is_platform_gift
        else "Spark records a gift to the Legend",
        metadata={"group": str(group_id), "amount": amount, "platform_gift": is_platform_gift},
    )
    notify(
        db,
        recipient_id,
        "gift.pending",
        board=group.name,
        giver=giver.display_name,
        group_id=str(group_id),
        gift_id=str(gift.id),
    )
    if is_platform_gift:
        _notify_active_admins_gift(
            db,
            group=group,
            giver=giver,
            gift=gift,
            exclude={giver_user_id, recipient_id},
        )
    return gift


def _mark_gift_notifications_read(
    db: Session,
    group_id: uuid.UUID,
    recipient_id: uuid.UUID | None,
    *,
    gift_id: uuid.UUID | None = None,
) -> None:
    """Mark unread gift.pending notifications for this gift/board as read."""
    stmt = select(Notification).where(
        Notification.event_type == "gift.pending",
        Notification.read_at.is_(None),
    )
    if recipient_id is not None:
        stmt = stmt.where(Notification.user_id == recipient_id)
    for note in db.execute(stmt).scalars():
        if gift_id is not None:
            note_gift_id = note.params.get("gift_id")
            if note_gift_id == str(gift_id) or (
                not note_gift_id and note.params.get("group_id") == str(group_id)
            ):
                note.read_at = now()
        elif note.params.get("group_id") == str(group_id):
            note.read_at = now()


def remind_gift(db: Session, gift_id: uuid.UUID, actor: uuid.UUID) -> Gift:
    """Re-alert the recipient (and admins for RISE 20 System gifts) that a gift was sent."""
    gift = _gift_or_404(db, gift_id)
    if gift.giver_user_id != actor:
        raise ApiError(403, "Only the Spark who sent this gift can alert the Legend.")
    if gift.status != "pending":
        raise ApiError(409, "Only a pending gift can alert the Legend.")
    group = db.get(CommunityGroup, gift.group_id)
    giver = db.get(User, actor)
    is_platform_gift = is_managed_system_account(
        db, gift.recipient_user_id
    ) and gift.recipient_user_id == get_platform_collector_id(db)
    _mark_gift_notifications_read(
        db,
        gift.group_id,
        None if is_platform_gift else gift.recipient_user_id,
        gift_id=gift.id,
    )
    notify(
        db,
        gift.recipient_user_id,
        "gift.pending",
        board=group.name if group else "",
        giver=giver.display_name if giver else "A Spark",
        group_id=str(gift.group_id),
        gift_id=str(gift.id),
    )
    if is_platform_gift and group is not None and giver is not None:
        _notify_active_admins_gift(
            db,
            group=group,
            giver=giver,
            gift=gift,
            exclude={actor, gift.recipient_user_id},
        )
    audit.record(
        db,
        actor=actor,
        action="gift.remind",
        target_type="gift",
        target_id=gift.id,
        reason="Spark marked gift as sent and alerted the Legend",
        metadata={"group": str(gift.group_id)},
    )
    return gift


def is_managed_system_account(db: Session, user_id: uuid.UUID) -> bool:
    """True for accounts created by an administrator or automatically by the system."""
    return (
        db.execute(
            select(AuditLog.id)
            .where(
                AuditLog.action == "member.create",
                AuditLog.target_type == "user",
                AuditLog.target_id == str(user_id),
            )
            .limit(1)
        ).first()
        is not None
    )


def ensure_board_system_legend(db: Session, group: CommunityGroup) -> User:
    """Ensure Seat 1 on `group` holds a confirmed Legend, auto-creating one if open."""
    seat1 = db.execute(
        select(GroupPosition)
        .where(GroupPosition.group_id == group.id, GroupPosition.seat_index == 1)
        .with_for_update()
    ).scalar_one()
    if seat1.user_id is not None:
        existing = db.get(User, seat1.user_id)
        if existing is not None:
            return existing

    level = db.get(CommunityLevel, group.level_id)
    assert level is not None
    level_slug = level.code.lower()
    while True:
        tag = secrets.token_hex(3)
        username = f"legend_{level_slug}_{tag}"
        email = f"legend.{level_slug}.{tag}@rise-20.com"
        collision = db.execute(
            select(User.id)
            .where(or_(func.lower(User.username) == username, func.lower(User.email) == email))
            .limit(1)
        ).first()
        if collision is None:
            break

    user = User(
        username=username,
        display_name=f"{group.name} Legend"[:80],
        email=email,
        country="CM",
        password_hash=hash_password(secrets.token_urlsafe(24)),
        role="member",
        account_status="active",
        email_verified_at=now(),
        current_level_id=level.id,
    )
    db.add(user)
    db.flush()
    db.add(ProfilePrivacy(user_id=user.id))

    seat1.user_id = user.id
    seat1.status = "confirmed"
    seat1.assigned_at = now()
    db.add(
        StatusEvent(
            subject_user_id=user.id,
            event_type="seat.assigned",
            old_status=None,
            new_status="1",
            actor_user_id=None,
            reason=f"Auto-created system Legend for {group.name}",
        )
    )
    audit.record(
        db,
        actor=None,
        action="member.create",
        target_type="user",
        target_id=user.id,
        reason=f"Auto-created system Legend for {group.name}",
        metadata={"auto_created_legend": True, "group": str(group.id), "level": level.code},
    )
    audit.record(
        db,
        actor=None,
        action="group.seat_legend",
        target_type="group",
        target_id=group.id,
        reason="Auto-seated system Legend on new board",
        metadata={"legend": str(user.id), "auto_created": True},
    )
    admin_ids = list(
        db.execute(
            select(User.id).where(
                User.role.in_(("administrator", "super_administrator")),
                User.account_status == "active",
            )
        ).scalars()
    )
    for admin_id in admin_ids:
        notify(
            db,
            admin_id,
            "admin.system_legend_created",
            email=False,
            board=group.name,
            level=level.display_name,
            member_name=user.display_name,
            member_id=str(user.id),
            group_id=str(group.id),
        )
    db.flush()
    return user


def _is_legend_system_owned(db: Session, user_id: uuid.UUID) -> bool:
    user = db.get(User, user_id)
    if user is None:
        return True
    return user.account_status == "suspended" or user.system_owned_at is not None


def _maybe_promote_spark_inward(
    db: Session,
    group_id: uuid.UUID,
    user_id: uuid.UUID,
    *,
    actor: uuid.UUID | None,
) -> int | None:
    """Slide a newly confirmed Spark into an open Guide/Builder seat on the same side.

    Applies strictly from IGNITE upward (GENESIS boards keep their fixed seating).
    Filling order is Guide -> Builder 1 -> Builder 2 (left: 2, 4, 5; right: 3, 6, 7).
    Once a branch's inner seats are all occupied, nothing slides.
    """
    group = db.get(CommunityGroup, group_id)
    if group is None or group.status != "active":
        return None
    level = db.get(CommunityLevel, group.level_id)
    if level is None or level.code == "GENESIS":
        return None
    pos = db.execute(
        select(GroupPosition)
        .where(GroupPosition.group_id == group_id, GroupPosition.user_id == user_id)
        .with_for_update()
    ).scalar_one_or_none()
    if pos is None or pos.status != "confirmed" or pos.seat_index not in SPARK_SEATS:
        return None

    if pos.seat_index in LEFT_SPARK_SEATS:
        if group.left_split_at is not None:
            return None
        inner_seats = LEFT_INNER_SEATS
    else:
        if group.right_split_at is not None:
            return None
        inner_seats = RIGHT_INNER_SEATS

    candidates = {
        p.seat_index: p
        for p in db.execute(
            select(GroupPosition)
            .where(GroupPosition.group_id == group_id, GroupPosition.seat_index.in_(inner_seats))
            .with_for_update()
        ).scalars()
    }
    target_pos: GroupPosition | None = None
    for idx in inner_seats:
        cand = candidates.get(idx)
        if cand is not None and cand.user_id is None:
            target_pos = cand
            break
    if target_pos is None:
        return None

    old_seat = pos.seat_index
    assigned_at = pos.assigned_at
    pos.user_id = None
    pos.status = "open"
    pos.assigned_at = None
    db.flush()

    target_pos.user_id = user_id
    target_pos.status = "confirmed"
    target_pos.assigned_at = assigned_at or now()
    db.flush()

    new_role = ROLE_LABEL[seat(target_pos.seat_index).role]
    db.add(
        StatusEvent(
            subject_user_id=user_id,
            event_type="seat.promoted_inward",
            old_status=str(old_seat),
            new_status=str(target_pos.seat_index),
            actor_user_id=actor,
            reason=f"Promoted into open {new_role} seat on confirmation",
        )
    )
    audit.record(
        db,
        actor=actor,
        action="seat.promoted_inward",
        target_type="group",
        target_id=group.id,
        reason=f"Spark seat {old_seat} promoted inward to {new_role} seat {target_pos.seat_index}",
        metadata={"member": str(user_id), "from_seat": old_seat, "to_seat": target_pos.seat_index},
    )
    notify(
        db,
        user_id,
        "seat.promoted_inward",
        board=group.name,
        role=new_role,
        seat=str(target_pos.seat_index),
    )
    return target_pos.seat_index


def confirm_gift(db: Session, gift_id: uuid.UUID, actor: uuid.UUID) -> Gift:
    """The Legend (or staff if the Legend is system-owned/suspended) confirms a gift."""
    gift = _gift_or_404(db, gift_id)
    if gift.status != "pending":
        raise ApiError(409, "Only a pending gift can be confirmed.")
    if gift.recipient_user_id != actor:
        actor_user = db.get(User, actor)
        staff_can_confirm = actor_user is not None and (
            (actor_user.role in STAFF and _is_legend_system_owned(db, gift.recipient_user_id))
            or (
                actor_user.role in ("administrator", "super_administrator")
                and is_managed_system_account(db, gift.recipient_user_id)
            )
        )
        if not staff_can_confirm:
            raise ApiError(403, "Only the Legend who receives this gift can confirm it.")
    gift.status = "confirmed"
    gift.confirmed_at = now()
    gift.confirmed_by = actor
    db.add(
        StatusEvent(
            subject_user_id=gift.giver_user_id,
            event_type="gift.confirmed",
            old_status="pending",
            new_status="confirmed",
            actor_user_id=actor,
            reason="Legend confirmed receipt of the gift",
        )
    )
    audit.record(
        db,
        actor=actor,
        action="gift.confirm",
        target_type="gift",
        target_id=gift.id,
        reason="Legend confirmed receipt",
        metadata={"amount": gift.amount},
    )
    group = db.get(CommunityGroup, gift.group_id)
    notify(db, gift.giver_user_id, "gift.confirmed", board=group.name if group else "")
    _mark_gift_notifications_read(db, gift.group_id, None, gift_id=gift.id)
    # The gift is the Spark's welcome step: confirming it confirms their seat,
    # which may slide them inward (IGNITE+), advance their upline, and split the board.
    giver_position = db.execute(
        select(GroupPosition).where(
            GroupPosition.group_id == gift.group_id,
            GroupPosition.user_id == gift.giver_user_id,
        )
    ).scalar_one_or_none()
    if giver_position is not None and giver_position.status == "pending":
        giver_position.status = "confirmed"
        db.add(
            StatusEvent(
                subject_user_id=gift.giver_user_id,
                event_type="seat.auto_confirmed",
                old_status="pending",
                new_status="confirmed",
                actor_user_id=actor,
                reason="Gift confirmed (brief §7-§8)",
            )
        )
        db.flush()
        _maybe_promote_spark_inward(db, gift.group_id, gift.giver_user_id, actor=actor)
        maybe_advance_upline(db, gift.giver_user_id, actor=actor)
        maybe_auto_split(db, gift.group_id, actor=actor)
    maybe_offer_legend_upgrade(db, gift.group_id)
    return gift


def confirm_seat_and_sync_gift(
    db: Session,
    *,
    group: CommunityGroup,
    position: GroupPosition,
    actor: uuid.UUID,
) -> None:
    """Confirm a pending seat from the board, syncing any pending gift and sliding inward."""
    assert position.user_id is not None
    member_id = position.user_id
    position.status = "confirmed"
    db.add(
        StatusEvent(
            subject_user_id=member_id,
            event_type="seat.confirmed",
            old_status="pending",
            new_status=str(position.seat_index),
            actor_user_id=actor,
            reason="confirmed by the Legend from the board",
        )
    )
    notify(db, member_id, "seat.confirmed", board=group.name)
    audit.record(
        db,
        actor=actor,
        approver=None,
        action="seat.confirm",
        target_type="group",
        target_id=group.id,
        reason="Legend confirmed the seat from the board",
        metadata={"seat": position.seat_index, "member": str(member_id)},
    )
    pending_gift = db.execute(
        select(Gift).where(
            Gift.group_id == group.id,
            Gift.giver_user_id == member_id,
            Gift.status == "pending",
        )
    ).scalar_one_or_none()
    if pending_gift is not None:
        pending_gift.status = "confirmed"
        pending_gift.confirmed_at = now()
        pending_gift.confirmed_by = actor
        db.add(
            StatusEvent(
                subject_user_id=member_id,
                event_type="gift.confirmed",
                old_status="pending",
                new_status="confirmed",
                actor_user_id=actor,
                reason="Confirmed via board seat",
            )
        )
        audit.record(
            db,
            actor=actor,
            action="gift.confirm",
            target_type="gift",
            target_id=pending_gift.id,
            reason="Synced with board seat confirmation",
            metadata={"amount": pending_gift.amount},
        )
        notify(db, member_id, "gift.confirmed", board=group.name)
        _mark_gift_notifications_read(db, group.id, None, gift_id=pending_gift.id)
    db.flush()
    _maybe_promote_spark_inward(db, group.id, member_id, actor=actor)
    maybe_advance_upline(db, member_id, actor=actor)
    maybe_auto_split(db, group.id, actor=actor)
    maybe_offer_legend_upgrade(db, group.id)


def dispute_gift(db: Session, gift_id: uuid.UUID, *, reason: str, actor: uuid.UUID) -> Gift:
    """Either party disputes a gift; staff later resolve it."""
    gift = _gift_or_404(db, gift_id)
    if gift.status not in ("pending", "confirmed"):
        raise ApiError(409, "This gift can't be disputed now.")
    if actor not in (gift.giver_user_id, gift.recipient_user_id):
        raise ApiError(403, "Only the giver or the Legend can dispute this gift.")
    gift.status = "disputed"
    gift.disputed_at = now()
    gift.disputed_by = actor
    gift.dispute_reason = reason
    audit.record(
        db,
        actor=actor,
        action="gift.dispute",
        target_type="gift",
        target_id=gift.id,
        reason=reason,
        metadata={"amount": gift.amount},
    )
    return gift


def resolve_gift(db: Session, gift_id: uuid.UUID, *, note: str, actor: uuid.UUID) -> Gift:
    """An administrator resolves a dispute, marking the gift resolved."""
    gift = _gift_or_404(db, gift_id)
    if gift.status != "disputed":
        raise ApiError(409, "Only a disputed gift can be resolved.")
    gift.status = "resolved"
    gift.resolved_at = now()
    gift.resolved_by = actor
    gift.resolution_note = note
    audit.record(
        db,
        actor=actor,
        action="gift.resolve",
        target_type="gift",
        target_id=gift.id,
        reason=note,
        metadata={"amount": gift.amount},
    )
    return gift


def split_board(
    db: Session,
    group_id: uuid.UUID,
    *,
    actor: uuid.UUID | None = None,
    branch: SplitBranch | None = None,
) -> tuple[CommunityGroup, ...]:
    """Split one full side (or both sides) into successor board(s) at the same level.

    Per-branch progression (same level, e.g. GENESIS -> GENESIS):
    - Left:  2 -> 1, 4 -> 2, 5 -> 3, 8 -> 4, 9 -> 5, 10 -> 6, 11 -> 7
    - Right: 3 -> 1, 6 -> 2, 7 -> 3, 12 -> 4, 13 -> 5, 14 -> 6, 15 -> 7
    - Spark seats 8-15 on each new board start open.

    Once both sides of the original board have split and no seats remain occupied
    in the other branch, the original board is archived. Otherwise it stays
    active with the Legend in place. Moving to the next level (e.g. IGNITE)
    always goes through a separate board via `maybe_offer_legend_upgrade`.

    Returns the created successor board(s), in left-then-right order.
    """
    group = db.execute(
        select(CommunityGroup).where(CommunityGroup.id == group_id).with_for_update()
    ).scalar_one_or_none()
    if group is None:
        raise ApiError(404, "That board wasn't found.")
    if group.status != "active":
        raise ApiError(409, "Only active boards can be split.")

    level = db.get(CommunityLevel, group.level_id)
    assert level is not None
    if level.code == "APEX":
        raise ApiError(409, "Cannot split beyond the highest level.")

    positions = list(
        db.execute(
            select(GroupPosition)
            .where(GroupPosition.group_id == group_id)
            .order_by(GroupPosition.seat_index)
            .with_for_update()
        ).scalars()
    )
    by_seat = {p.seat_index: p for p in positions}

    def is_full(side: SplitBranch) -> bool:
        return all(i in by_seat and by_seat[i].user_id is not None for i in BRANCH_SEATS[side])

    if branch is not None:
        if not is_full(branch):
            raise ApiError(409, f"The {branch} side of the board is not full.")
        to_split: tuple[SplitBranch, ...] = (branch,)
    else:
        left_full = is_full("left")
        right_full = is_full("right")
        if left_full and right_full:
            to_split = ("left", "right")
        elif left_full:
            to_split = ("left",)
        elif right_full:
            to_split = ("right",)
        else:
            raise ApiError(409, "At least one side of the board must be full to split.")

    split_time = now()
    moved_ids: set[uuid.UUID] = set()
    for side in to_split:
        for old_seat, _new_seat in BRANCH_PROMOTION[side]:
            uid = by_seat[old_seat].user_id
            if uid is not None:
                moved_ids.add(uid)
    moved_users = users_by_id(db, moved_ids)
    created: list[CommunityGroup] = []
    plans: list[tuple[SplitBranch, CommunityGroup, list[tuple[int, int, uuid.UUID]]]] = []
    for side in to_split:
        successor = create_group(
            db,
            name=f"{level.display_name} {side.title()}",
            level_code=level.code,
            actor=actor,
            reason="board split",
        )
        moves: list[tuple[int, int, uuid.UUID]] = []
        snapshot: dict[str, dict[str, str]] = {}
        for old_seat, new_seat in BRANCH_PROMOTION[side]:
            uid = by_seat[old_seat].user_id
            assert uid is not None
            moves.append((old_seat, new_seat, uid))
            ref = member_ref(moved_users[uid])
            snapshot[str(old_seat)] = {
                "member_id": str(ref.member_id),
                "display_name": ref.display_name,
                "initials": ref.initials,
            }
        created.append(successor)
        plans.append((side, successor, moves))
        if side == "left":
            group.left_split_at = split_time
            group.left_split_snapshot = snapshot
        else:
            group.right_split_at = split_time
            group.right_split_snapshot = snapshot

    remaining_branch_occupied = any(
        by_seat[i].user_id is not None
        for side in ("left", "right")
        if side not in to_split
        for i in BRANCH_SEATS[side]
    )
    archive_board = (
        group.left_split_at is not None
        and group.right_split_at is not None
        and not remaining_branch_occupied
    )
    board_legend_id = by_seat[1].user_id

    # Vacate all seats being moved so the uniqueness constraint (one seat per
    # member) is satisfied before we assign new seats. The flush makes those
    # releases visible before the new assignments are inserted.
    for side in to_split:
        for old_seat in BRANCH_SEATS[side]:
            pos = by_seat[old_seat]
            pos.user_id = None
            pos.status = "open"
            pos.assigned_at = None
    if archive_board and by_seat[1].user_id is not None:
        by_seat[1].user_id = None
        by_seat[1].status = "open"
        by_seat[1].assigned_at = None
    db.flush()

    for side, successor, moves in plans:
        for old_seat, new_seat, user_id in moves:
            _assign(db, successor.id, user_id, new_seat, actor, level, level)
            notify(
                db,
                user_id,
                "board.split",
                email=False,
                old_board=group.name,
                new_board=successor.name,
                old_level=level.display_name,
                new_level=level.display_name,
                new_level_code=level.code,
                old_role=ROLE_LABEL[seat(old_seat).role],
                new_role=ROLE_LABEL[seat(new_seat).role],
                branch=side,
            )

    # Once 4+ Sparks have gifted/confirmed (including on the first single-side
    # split), unlock a separate next-level board for the Legend via a compulsory popup.
    if archive_board:
        group.status = "archived"
    db.flush()
    maybe_offer_legend_upgrade(
        db,
        group.id,
        legend_user_id=board_legend_id,
    )

    metadata: dict[str, object] = {
        "old_group": str(group.id),
        "branches": list(to_split),
        "created_groups": [str(g.id) for g in created],
        "archived": archive_board,
        "old_level": level.code,
        "new_level": level.code,
    }
    for side, successor, _moves in plans:
        metadata[f"{side}_group"] = str(successor.id)

    audit.record(
        db,
        actor=actor,
        action="board.split",
        target_type="community_group",
        target_id=group.id,
        reason=f"Split {', '.join(to_split)} into {', '.join(str(g.id) for g in created)}",
        metadata=metadata,
    )

    return tuple(created)


def complete_board(
    db: Session, group_id: uuid.UUID, *, actor: uuid.UUID | None = None
) -> CommunityGroup:
    """Complete a full APEX board (brief §12).

    The board is marked completed and its members are notified. No new board is
    created: restarting a cycle is a separate, manual decision.
    """
    group = group_or_404(db, group_id)
    if group.status != "active":
        raise ApiError(409, "Only active boards can be completed.")
    level = db.get(CommunityLevel, group.level_id)
    assert level is not None
    if level.code != "APEX":
        raise ApiError(409, "Only an APEX board can be completed; split the others.")
    positions = list(
        db.execute(select(GroupPosition).where(GroupPosition.group_id == group_id)).scalars()
    )
    if any(p.user_id is None for p in positions):
        raise ApiError(409, "Only a full board can be completed.")
    group.status = "completed"
    audit.record(
        db,
        actor=actor,
        action="board.complete",
        target_type="community_group",
        target_id=group.id,
        reason="APEX board full: progression cycle complete",
        metadata={"group": str(group.id), "level": level.code},
    )
    for pos in positions:
        if pos.user_id is not None:
            notify(db, pos.user_id, "board.completed", board=group.name)
    return group


def maybe_auto_split(db: Session, group_id: uuid.UUID, *, actor: uuid.UUID | None = None) -> bool:
    """Split either side (or complete at APEX) as soon as it is ready.

    For non-APEX boards, a side is ready when all 7 seats in that branch are
    occupied and all 4 Sparks on that side are confirmed. Either side splits on
    its own without waiting for the other. At APEX, the board completes only
    once all 15 seats are occupied and all 8 Sparks are confirmed.

    Returns True when a split or completion occurred.
    """
    group = db.get(CommunityGroup, group_id)
    if group is None or group.status != "active":
        return False
    level = db.get(CommunityLevel, group.level_id)
    assert level is not None
    if level.code == "APEX":
        unready = db.execute(
            select(func.count())
            .select_from(GroupPosition)
            .where(
                GroupPosition.group_id == group_id,
                or_(
                    and_(
                        GroupPosition.seat_index.in_(SPARK_SEATS),
                        GroupPosition.status != "confirmed",
                    ),
                    GroupPosition.user_id.is_(None),
                ),
            )
        ).scalar_one()
        if unready > 0:
            return False
        try:
            complete_board(db, group_id, actor=actor)
        except ApiError:
            return False
        return True

    positions = list(
        db.execute(select(GroupPosition).where(GroupPosition.group_id == group_id)).scalars()
    )
    by_seat = {p.seat_index: p for p in positions}

    def side_ready(side: SplitBranch) -> bool:
        return all(
            i in by_seat and by_seat[i].user_id is not None for i in BRANCH_SEATS[side]
        ) and all(by_seat[i].status == "confirmed" for i in BRANCH_SPARK_SEATS[side])

    left_ready = side_ready("left")
    right_ready = side_ready("right")
    if not left_ready and not right_ready:
        return False
    try:
        if left_ready and right_ready:
            split_board(db, group_id, actor=actor)
        elif left_ready:
            split_board(db, group_id, actor=actor, branch="left")
        else:
            split_board(db, group_id, actor=actor, branch="right")
    except ApiError:
        return False
    return True


def sweep_ready_boards(db: Session) -> int:
    """Split (or complete) any active board that already has a ready side.

    Runs on server startup and periodically in the background loop as a safety
    net so no ready board ever waits for a manual split.
    """
    group_ids = list(
        db.execute(select(CommunityGroup.id).where(CommunityGroup.status == "active")).scalars()
    )
    splits = 0
    offers = 0
    legends_seeded = 0
    for gid in group_ids:
        grp = db.get(CommunityGroup, gid)
        if grp is not None and _is_empty_board(db, gid):
            lv = db.get(CommunityLevel, grp.level_id)
            if lv is not None and lv.code != "GENESIS":
                ensure_board_system_legend(db, grp)
                legends_seeded += 1
        if maybe_auto_split(db, gid, actor=None):
            splits += 1
        if maybe_offer_legend_upgrade(db, gid) is not None:
            offers += 1
    expired_upgrades = enforce_expired_upgrades(db)
    expired_gifts = enforce_expired_gifts(db)
    if splits or offers or legends_seeded or expired_upgrades or expired_gifts:
        db.commit()
    return splits


def _notify_staff_legend_takeover(
    db: Session, group: CommunityGroup | None, legend_user: User
) -> None:
    if group is None or group.status != "active":
        return
    staff_ids = list(
        db.execute(
            select(User.id).where(User.role.in_(STAFF), User.account_status == "active")
        ).scalars()
    )
    for sid in staff_ids:
        notify(
            db,
            sid,
            "board.legend_system_owned",
            legend=legend_user.display_name,
            board=group.name,
        )


def _take_over_account_for_expired_offer(db: Session, offer: BoardUpgradeOffer) -> None:
    """Expire a missed upgrade offer and transfer account ownership to the system."""
    offer.status = "expired"
    offer.decided_at = now()
    user = db.get(User, offer.user_id)
    from_group = db.get(CommunityGroup, offer.from_group_id)
    target_level = db.get(CommunityLevel, offer.target_level_id)
    audit.record(
        db,
        actor=None,
        action="account.system_takeover",
        target_type="user",
        target_id=offer.user_id,
        reason="Missed 24-hour compulsory board upgrade deadline",
        metadata={
            "offer": str(offer.id),
            "from_group": str(offer.from_group_id),
            "target_level": target_level.code if target_level is not None else "",
        },
    )
    if (
        user is not None
        and user.account_status == "active"
        and user.role not in ("administrator", "super_administrator")
        and not is_managed_system_account(db, user.id)
    ):
        user.account_status = "suspended"
        user.system_owned_at = now()
        revoke_all(db, user.id)
        db.add(
            StatusEvent(
                subject_user_id=user.id,
                event_type="account.system_owned",
                old_status="active",
                new_status="suspended",
                actor_user_id=None,
                reason="Missed 24-hour compulsory board upgrade deadline",
            )
        )
        notify(
            db,
            user.id,
            "account.system_owned",
            board=from_group.name if from_group is not None else "your board",
            target_level=target_level.display_name if target_level is not None else "next",
        )
        _notify_staff_legend_takeover(db, from_group, user)


def enforce_expired_upgrades(db: Session) -> int:
    """Transfer any accounts whose 24-hour compulsory upgrade deadline has elapsed."""
    expired_offers = list(
        db.execute(
            select(BoardUpgradeOffer)
            .where(
                BoardUpgradeOffer.status == "pending",
                BoardUpgradeOffer.expires_at.is_not(None),
                BoardUpgradeOffer.expires_at <= now(),
            )
            .with_for_update(skip_locked=True)
        ).scalars()
    )
    for offer in expired_offers:
        _take_over_account_for_expired_offer(db, offer)
    return len(expired_offers)


def enforce_expired_gifts(db: Session) -> int:
    """Vacate pending Spark seats and take over accounts whose 24h gift deadline elapsed.

    Disputed gifts have status ``disputed`` and are skipped until staff resolve them.
    """
    cutoff = now() - timedelta(hours=gift_payment_hours(db))
    expired_gifts = list(
        db.execute(
            select(Gift)
            .where(Gift.status == "pending", Gift.created_at <= cutoff)
            .with_for_update(skip_locked=True)
        ).scalars()
    )
    enforced = 0
    for gift in expired_gifts:
        pos = db.execute(
            select(GroupPosition)
            .where(
                GroupPosition.group_id == gift.group_id,
                GroupPosition.user_id == gift.giver_user_id,
            )
            .with_for_update()
        ).scalar_one_or_none()
        if pos is None or pos.status != "pending" or pos.seat_index not in SPARK_SEATS:
            continue
        group = db.get(CommunityGroup, gift.group_id)
        level = db.get(CommunityLevel, group.level_id) if group is not None else None
        gift.status = "resolved"
        gift.resolved_at = now()
        gift.resolution_note = (
            "Expired: 24-hour gift window missed; seat vacated and account taken over by system"
        )
        pos.user_id = None
        pos.status = "open"
        pos.assigned_at = None
        giver = db.get(User, gift.giver_user_id)
        audit.record(
            db,
            actor=None,
            action="account.system_takeover",
            target_type="user",
            target_id=gift.giver_user_id,
            reason="Missed 24-hour gift deadline after joining board",
            metadata={"gift": str(gift.id), "group": str(gift.group_id)},
        )
        if (
            giver is not None
            and giver.account_status == "active"
            and giver.role not in ("administrator", "super_administrator")
            and not is_managed_system_account(db, giver.id)
        ):
            giver.account_status = "suspended"
            giver.system_owned_at = now()
            revoke_all(db, giver.id)
            db.add(
                StatusEvent(
                    subject_user_id=giver.id,
                    event_type="account.system_owned",
                    old_status="active",
                    new_status="suspended",
                    actor_user_id=None,
                    reason="Missed 24-hour gift deadline after joining board",
                )
            )
            notify(
                db,
                giver.id,
                "account.system_owned",
                board=group.name if group is not None else "your board",
                target_level=level.display_name if level is not None else "next",
            )
            _notify_staff_legend_takeover(db, group, giver)
        enforced += 1
    return enforced


def _bump_user_level(
    db: Session,
    user_id: uuid.UUID,
    new_level: CommunityLevel,
    *,
    actor: uuid.UUID | None,
    reason: str,
) -> None:
    """Advance a member's profile level forward (never backwards)."""
    user = db.get(User, user_id)
    if user is None:
        return
    current = db.get(CommunityLevel, user.current_level_id) if user.current_level_id else None
    if current is not None and current.sort_order >= new_level.sort_order:
        return
    user.current_level_id = new_level.id
    db.add(
        StatusEvent(
            subject_user_id=user_id,
            event_type="level.updated",
            old_status=current.code if current is not None else None,
            new_status=new_level.code,
            actor_user_id=actor,
            reason=reason,
        )
    )


def _confirmed_spark_count(db: Session, group: CommunityGroup, legend_user_id: uuid.UUID) -> int:
    """How many Sparks have confirmed or gifted this Legend on this board (0-8)."""
    positions = list(
        db.execute(
            select(GroupPosition).where(
                GroupPosition.group_id == group.id, GroupPosition.seat_index.in_(SPARK_SEATS)
            )
        ).scalars()
    )
    by_seat = {p.seat_index: p for p in positions}
    spark_count = 0
    for idx in SPARK_SEATS:
        pos = by_seat.get(idx)
        live_confirmed = pos is not None and pos.status == "confirmed"
        split_confirmed = (idx in LEFT_SPARK_SEATS and group.left_split_at is not None) or (
            idx in RIGHT_SPARK_SEATS and group.right_split_at is not None
        )
        if live_confirmed or split_confirmed:
            spark_count += 1
    gift_count = db.execute(
        select(func.count())
        .select_from(Gift)
        .where(
            Gift.group_id == group.id,
            Gift.recipient_user_id == legend_user_id,
            Gift.status == "confirmed",
        )
    ).scalar_one()
    if board_needs_platform_first_gift(db, group):
        platform_confirmed = (
            db.execute(
                select(Gift.id)
                .where(
                    Gift.group_id == group.id,
                    Gift.recipient_user_id != legend_user_id,
                    Gift.status == "confirmed",
                )
                .limit(1)
            ).first()
            is not None
        )
        if not platform_confirmed:
            return 0
        return max(max(0, spark_count - 1), gift_count)
    return max(spark_count, gift_count)


def _is_empty_board(db: Session, group_id: uuid.UUID) -> bool:
    occupied = db.execute(
        select(func.count())
        .select_from(GroupPosition)
        .where(GroupPosition.group_id == group_id, GroupPosition.user_id.is_not(None))
    ).scalar_one()
    return occupied == 0


def _create_separate_level_board(db: Session, next_level: CommunityLevel) -> CommunityGroup:
    existing_count = db.execute(
        select(func.count())
        .select_from(CommunityGroup)
        .where(CommunityGroup.level_id == next_level.id)
    ).scalar_one()
    group = create_group(
        db,
        name=f"{next_level.display_name} Board {existing_count + 1}",
        level_code=next_level.code,
        actor=None,
        reason=f"Auto-created separate {next_level.display_name} board for upgrading Legend",
    )
    ensure_board_system_legend(db, group)
    db.flush()
    return group


def _pick_upgrade_seat(db: Session, group: CommunityGroup) -> tuple[int, bool] | None:
    """Choose a seat on a separate next-level board.

    Empty brand-new boards seat the founding pioneer at Legend seat 1.
    Non-empty boards always seat joiners in an open Spark seat (left branch
    first, excluding already-split branches) so joining always triggers a gift.
    On IGNITE+ boards, confirming a Spark slides them inward into any open
    Guide/Builder seat on that side.

    Returns ``(seat_index, is_founding_legend)`` or ``None`` if full.
    """
    if _is_empty_board(db, group.id):
        return (1, True)
    closed = _closed_branches(group)
    excluded: list[int] = []
    if "left" in closed:
        excluded.extend(LEFT_SPARK_SEATS)
    if "right" in closed:
        excluded.extend(RIGHT_SPARK_SEATS)
    stmt = select(GroupPosition.seat_index).where(
        GroupPosition.group_id == group.id,
        GroupPosition.user_id.is_(None),
        GroupPosition.seat_index >= 8,
    )
    if excluded:
        stmt = stmt.where(GroupPosition.seat_index.not_in(excluded))
    join_seat = next(
        iter(
            db.execute(
                stmt.order_by(
                    case((GroupPosition.seat_index.in_(LEFT_SPARK_SEATS), 0), else_=1),
                    GroupPosition.seat_index,
                )
            ).scalars()
        ),
        None,
    )
    if join_seat is not None:
        return (join_seat, False)
    return None


def maybe_offer_legend_upgrade(
    db: Session,
    group_id: uuid.UUID,
    *,
    legend_user_id: uuid.UUID | None = None,
    target_group_id: uuid.UUID | None = None,
) -> BoardUpgradeOffer | None:
    """Unlock a separate next-level board for a Legend once 4+ Sparks are confirmed.

    The Legend stays active on their current board until all 8 Sparks complete
    and both sides split; joining the next level happens via a compulsory popup
    on their account and never targets a same-level split child board.
    """
    group = db.get(CommunityGroup, group_id)
    if group is None:
        return None
    level = db.get(CommunityLevel, group.level_id)
    if level is None:
        return None
    levels = list(db.execute(select(CommunityLevel).order_by(CommunityLevel.sort_order)).scalars())
    idx = next(i for i, lv in enumerate(levels) if lv.id == level.id)
    if idx == len(levels) - 1:
        return None
    next_level = levels[idx + 1]

    legend_id = legend_user_id
    if legend_id is None:
        legend_pos = _legend_of(db, group_id)
        legend_id = legend_pos.user_id if legend_pos is not None else None
    if legend_id is None:
        return None

    existing = db.execute(
        select(BoardUpgradeOffer.id).where(
            BoardUpgradeOffer.user_id == legend_id,
            BoardUpgradeOffer.from_group_id == group.id,
        )
    ).first()
    if existing is not None:
        return None

    already_at_next = db.execute(
        select(GroupPosition.id)
        .join(CommunityGroup, CommunityGroup.id == GroupPosition.group_id)
        .where(
            GroupPosition.user_id == legend_id,
            CommunityGroup.level_id == next_level.id,
            CommunityGroup.status == "active",
        )
        .limit(1)
    ).first()
    if already_at_next is not None:
        return None

    if _confirmed_spark_count(db, group, legend_id) < 4:
        return None

    target: CommunityGroup | None = None
    if target_group_id is not None:
        cand = db.get(CommunityGroup, target_group_id)
        if (
            cand is not None
            and cand.id != group.id
            and cand.status == "active"
            and cand.level_id == next_level.id
            and _pick_upgrade_seat(db, cand) is not None
        ):
            target = cand

    if target is None:
        candidates = list(
            db.execute(
                select(CommunityGroup)
                .where(
                    CommunityGroup.level_id == next_level.id,
                    CommunityGroup.status == "active",
                )
                .order_by(CommunityGroup.created_at)
            ).scalars()
        )
        with_legend: list[CommunityGroup] = []
        without_legend: list[CommunityGroup] = []
        for cand in candidates:
            already_here = db.execute(
                select(GroupPosition.id).where(
                    GroupPosition.group_id == cand.id, GroupPosition.user_id == legend_id
                )
            ).first()
            if already_here is not None:
                continue
            if _pick_upgrade_seat(db, cand) is None:
                continue
            leg = _legend_of(db, cand.id)
            if leg is not None and leg.user_id is not None and leg.user_id != legend_id:
                with_legend.append(cand)
            else:
                without_legend.append(cand)
        if with_legend:
            target = with_legend[0]
        elif without_legend:
            target = without_legend[0]

    if target is None:
        target = _create_separate_level_board(db, next_level)

    offer = BoardUpgradeOffer(
        user_id=legend_id,
        from_group_id=group.id,
        target_group_id=target.id,
        target_level_id=next_level.id,
        status="pending",
        expires_at=now() + timedelta(hours=upgrade_join_hours(db)),
    )
    db.add(offer)
    db.flush()
    legend_user = db.get(User, legend_id)
    if legend_user is not None and legend_user.auto_join_next_board:
        try:
            decide_upgrade_offer(db, offer.id, decision="accept", actor=legend_id, auto_joined=True)
            return offer
        except ApiError:
            pass
    notify(
        db,
        legend_id,
        "board.upgrade_offer",
        from_board=group.name,
        target_board=target.name,
        target_level=next_level.display_name,
    )
    return offer


def pending_upgrade_offer(db: Session, user_id: uuid.UUID) -> BoardUpgradeOffer | None:
    return db.execute(
        select(BoardUpgradeOffer)
        .where(BoardUpgradeOffer.user_id == user_id, BoardUpgradeOffer.status == "pending")
        .order_by(BoardUpgradeOffer.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()


def _closed_branches(group: CommunityGroup) -> set[str]:
    closed: set[str] = set()
    if group.left_split_at is not None:
        closed.add("left")
    if group.right_split_at is not None:
        closed.add("right")
    return closed


def decide_upgrade_offer(
    db: Session,
    offer_id: uuid.UUID,
    *,
    decision: Literal["accept"] = "accept",
    actor: uuid.UUID,
    auto_joined: bool = False,
) -> BoardUpgradeOffer:
    """Seat a Legend onto the unlocked next-level board and auto-record their gift.

    Joining the next board is compulsory (no decline). The Legend keeps their
    seat on the previous board until its remaining Sparks finish and it archives.
    """
    del decision  # compulsory accept only
    offer = db.execute(
        select(BoardUpgradeOffer).where(BoardUpgradeOffer.id == offer_id).with_for_update()
    ).scalar_one_or_none()
    if offer is None or offer.user_id != actor:
        raise ApiError(404, "That board upgrade invitation wasn't found.")
    if offer.status != "pending":
        raise ApiError(409, "That invitation has already been answered.")
    if offer.expires_at is not None and offer.expires_at <= now():
        _take_over_account_for_expired_offer(db, offer)
        db.commit()
        raise ApiError(
            409,
            "Your 24-hour window to join has expired; this account is now owned by the system.",
        )

    already_at_level = db.execute(
        select(GroupPosition.id)
        .join(CommunityGroup, CommunityGroup.id == GroupPosition.group_id)
        .where(
            GroupPosition.user_id == actor,
            CommunityGroup.level_id == offer.target_level_id,
            CommunityGroup.status == "active",
        )
        .limit(1)
    ).scalar_one_or_none()
    if already_at_level is not None:
        raise ApiError(409, "You already have a seat at this level.")

    seated_group: CommunityGroup | None = None
    seat_index: int | None = None
    is_founding = False
    target = db.get(CommunityGroup, offer.target_group_id)
    if (
        target is not None
        and target.status == "active"
        and target.level_id == offer.target_level_id
    ):
        already_here = db.execute(
            select(GroupPosition.id).where(
                GroupPosition.group_id == target.id, GroupPosition.user_id == actor
            )
        ).first()
        if already_here is None:
            picked = _pick_upgrade_seat(db, target)
            if picked is not None:
                seat_index, is_founding = picked
                seated_group = target

    if seated_group is None or seat_index is None:
        others = list(
            db.execute(
                select(CommunityGroup)
                .where(
                    CommunityGroup.level_id == offer.target_level_id,
                    CommunityGroup.status == "active",
                    CommunityGroup.id != offer.target_group_id,
                )
                .order_by(CommunityGroup.created_at)
            ).scalars()
        )
        with_legend: list[tuple[CommunityGroup, int, bool]] = []
        without_legend: list[tuple[CommunityGroup, int, bool]] = []
        for candidate in others:
            already_here = db.execute(
                select(GroupPosition.id).where(
                    GroupPosition.group_id == candidate.id, GroupPosition.user_id == actor
                )
            ).first()
            if already_here is not None:
                continue
            picked = _pick_upgrade_seat(db, candidate)
            if picked is None:
                continue
            leg = _legend_of(db, candidate.id)
            if leg is not None and leg.user_id is not None and leg.user_id != actor:
                with_legend.append((candidate, picked[0], picked[1]))
            else:
                without_legend.append((candidate, picked[0], picked[1]))
        chosen = with_legend[0] if with_legend else (without_legend[0] if without_legend else None)
        if chosen is not None:
            seated_group, seat_index, is_founding = chosen

    from_group = db.get(CommunityGroup, offer.from_group_id)
    old_level = db.get(CommunityLevel, from_group.level_id) if from_group is not None else None
    new_level = db.get(CommunityLevel, offer.target_level_id)
    assert new_level is not None

    if seated_group is None or seat_index is None:
        seated_group = _create_separate_level_board(db, new_level)
        picked = _pick_upgrade_seat(db, seated_group)
        assert picked is not None
        seat_index, is_founding = picked
    else:
        target_leg = _legend_of(db, seated_group.id)
        if is_founding or target_leg is None or target_leg.user_id is None:
            ensure_board_system_legend(db, seated_group)
            picked = _pick_upgrade_seat(db, seated_group)
            if picked is None:
                seated_group = _create_separate_level_board(db, new_level)
                picked = _pick_upgrade_seat(db, seated_group)
                assert picked is not None
            seat_index, is_founding = picked

    position = db.execute(
        select(GroupPosition).where(
            GroupPosition.group_id == seated_group.id,
            GroupPosition.seat_index == seat_index,
        )
    ).scalar_one()
    position.user_id = actor
    position.status = "confirmed" if is_founding else "pending"
    position.assigned_at = now()
    _bump_user_level(
        db,
        actor,
        new_level,
        actor=actor,
        reason=f"Joined {seated_group.name} ({new_level.display_name})",
    )
    db.add(
        StatusEvent(
            subject_user_id=actor,
            event_type="seat_change",
            old_status=old_level.code if old_level is not None else None,
            new_status=new_level.code,
            actor_user_id=actor,
            reason=f"Joined upgraded board {seated_group.name}",
        )
    )
    db.flush()

    # Joining is gifting: automatically record the gift to the new board's Legend.
    target_legend = _legend_of(db, seated_group.id)
    if (
        not is_founding
        and seat(seat_index).role == "spark"
        and target_legend is not None
        and target_legend.user_id is not None
        and target_legend.user_id != actor
    ):
        create_gift(db, group_id=seated_group.id, giver_user_id=actor, actor=actor)

    offer.target_group_id = seated_group.id
    offer.status = "accepted"
    offer.decided_at = now()
    if auto_joined:
        gift_deadline = now() + timedelta(hours=gift_payment_hours(db))
        notify(
            db,
            actor,
            "board.auto_joined",
            from_board=from_group.name if from_group is not None else "your previous board",
            target_board=seated_group.name,
            target_level=new_level.display_name,
            target_group_id=str(seated_group.id),
            gift_deadline_at=gift_deadline.isoformat(),
        )
    audit.record(
        db,
        actor=actor,
        action="board_upgrade.auto_accept" if auto_joined else "board_upgrade.accept",
        target_type="community_group",
        target_id=seated_group.id,
        reason="Auto-joined upgraded board and sent gift"
        if auto_joined
        else "Legend joined upgraded board and sent gift",
        metadata={"offer": str(offer.id), "seat": seat_index, "auto_joined": auto_joined},
    )
    db.flush()
    maybe_auto_split(db, seated_group.id, actor=actor)
    return offer


def seat_board_legend(
    db: Session,
    *,
    group_id: uuid.UUID,
    member_id: uuid.UUID,
    displace_existing_legend: bool = True,
    actor: uuid.UUID,
    reason: str,
) -> tuple[GroupPosition, uuid.UUID | None, int | None]:
    """Seat an active member directly at Seat 1 (confirmed Legend) on a board.

    If Seat 1 is already occupied (e.g. a pioneering member who created the
    empty board before a house/founder Legend was added) and
    ``displace_existing_legend`` is True, the displaced member moves into the
    first open Spark seat (Left branch first, excluding already-split sides)
    as ``pending`` and automatically receives a pending Gift record pointing
    to the new Legend.
    """
    group = db.execute(
        select(CommunityGroup).where(CommunityGroup.id == group_id).with_for_update()
    ).scalar_one_or_none()
    if group is None:
        raise ApiError(404, "That board wasn't found.")
    if group.status != "active":
        raise ApiError(409, "Only active boards can have a Legend seated.")
    member = db.get(User, member_id)
    if member is None or member.account_status != "active":
        raise ApiError(
            422, "That member can't be seated.", fields={"member_id": "Choose an active member."}
        )
    already_here = db.execute(
        select(GroupPosition.id).where(
            GroupPosition.group_id == group.id, GroupPosition.user_id == member_id
        )
    ).first()
    if already_here is not None:
        raise ApiError(409, "That member already has a seat on this board.")

    seat1 = db.execute(
        select(GroupPosition)
        .where(GroupPosition.group_id == group.id, GroupPosition.seat_index == 1)
        .with_for_update()
    ).scalar_one()
    old_legend_id = seat1.user_id
    displaced_seat: int | None = None

    if old_legend_id is not None:
        if not displace_existing_legend:
            raise ApiError(409, "Seat 1 already has a Legend.")
        closed = _closed_branches(group)
        excluded: list[int] = []
        if "left" in closed:
            excluded.extend(LEFT_SPARK_SEATS)
        if "right" in closed:
            excluded.extend(RIGHT_SPARK_SEATS)
        stmt = select(GroupPosition.seat_index).where(
            GroupPosition.group_id == group.id,
            GroupPosition.user_id.is_(None),
            GroupPosition.seat_index >= 8,
        )
        if excluded:
            stmt = stmt.where(GroupPosition.seat_index.not_in(excluded))
        displaced_seat = next(
            iter(
                db.execute(
                    stmt.order_by(
                        case((GroupPosition.seat_index.in_(LEFT_SPARK_SEATS), 0), else_=1),
                        GroupPosition.seat_index,
                    )
                ).scalars()
            ),
            None,
        )
        if displaced_seat is None:
            raise ApiError(409, "No open Spark seat is available to move the current Legend into.")
        spark_pos = db.execute(
            select(GroupPosition)
            .where(GroupPosition.group_id == group.id, GroupPosition.seat_index == displaced_seat)
            .with_for_update()
        ).scalar_one()
        seat1.user_id = None
        seat1.status = "open"
        seat1.assigned_at = None
        db.flush()
        spark_pos.user_id = old_legend_id
        spark_pos.status = "pending"
        spark_pos.assigned_at = now()
        db.flush()
        db.add(
            StatusEvent(
                subject_user_id=old_legend_id,
                event_type="seat.reassigned",
                old_status="1",
                new_status=str(displaced_seat),
                actor_user_id=actor,
                reason=reason,
            )
        )

    seat1.user_id = member_id
    seat1.status = "confirmed"
    seat1.assigned_at = now()
    db.flush()

    level = db.get(CommunityLevel, group.level_id)
    assert level is not None
    _bump_user_level(
        db,
        member_id,
        level,
        actor=actor,
        reason=f"Seated as Legend on {group.name}: {reason}",
    )
    db.add(
        StatusEvent(
            subject_user_id=member_id,
            event_type="seat.assigned",
            old_status=None,
            new_status="1",
            actor_user_id=actor,
            reason=reason,
        )
    )
    notify(db, member_id, "group.assigned", board=group.name, role="Legend")
    audit.record(
        db,
        actor=actor,
        action="group.seat_legend",
        target_type="group",
        target_id=group.id,
        reason=reason,
        metadata={
            "legend": str(member_id),
            "displaced_legend": str(old_legend_id) if old_legend_id is not None else None,
            "displaced_to_seat": displaced_seat,
        },
    )
    if old_legend_id is not None and displaced_seat is not None:
        existing_gift = db.execute(
            select(Gift.id).where(
                Gift.group_id == group.id,
                Gift.giver_user_id == old_legend_id,
                Gift.status.in_(("pending", "confirmed", "disputed")),
            )
        ).first()
        if existing_gift is None:
            create_gift(db, group_id=group.id, giver_user_id=old_legend_id, actor=actor)
    db.flush()
    return (seat1, old_legend_id, displaced_seat)


def _assign(
    db: Session,
    group_id: uuid.UUID,
    user_id: uuid.UUID,
    seat_index: int,
    actor: uuid.UUID | None,
    old_level: CommunityLevel,
    new_level: CommunityLevel,
) -> None:
    """Seat a member on an existing GroupPosition, update level, and record StatusEvent."""
    position = db.execute(
        select(GroupPosition).where(
            GroupPosition.group_id == group_id,
            GroupPosition.seat_index == seat_index,
        )
    ).scalar_one()
    position.user_id = user_id
    position.status = "confirmed"
    split_reason = (
        f"Board split ({new_level.display_name})"
        if old_level.id == new_level.id
        else f"Board split: {old_level.display_name} -> {new_level.display_name}"
    )
    _bump_user_level(
        db,
        user_id,
        new_level,
        actor=actor,
        reason=split_reason,
    )

    db.add(
        StatusEvent(
            subject_user_id=user_id,
            event_type="seat_change",
            old_status=old_level.code,
            new_status=new_level.code,
            actor_user_id=actor,
            reason=split_reason,
        )
    )
