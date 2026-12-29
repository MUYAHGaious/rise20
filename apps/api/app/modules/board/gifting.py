"""Board split mechanics and the gift ledger.

The board is a 15-seat structure (see `app.domain.board`) with two independent
7-seat branches (left and right) under a shared Legend (seat 1). As soon as
either side is full (and for auto-split, all 4 Sparks on that side are
confirmed), that side splits into a new board at the next level without waiting
for the other side: Guide -> Legend (seat 1), Builders -> Guides (seats 2-3),
Sparks -> Builders (seats 4-7), with Spark seats 8-15 open. Once both sides
have split, the old Legend steps down to Spark seat 8 on the newly created
board and the original board is archived. At APEX, the final board, a full
board is completed instead of split (brief §12).

Gifts are tracked separately from progression (brief §7): a Spark records a
gift to the Legend, the Legend confirms receipt, either party may dispute, and
staff resolve disputes. Amounts are integer cents from the configured entry
amounts; the platform records gifts, it does not move money.
"""

import uuid
from typing import Final, Literal, cast

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app import audit
from app.db.models import (
    AppConfig,
    CommunityGroup,
    CommunityLevel,
    Gift,
    GroupPosition,
    StatusEvent,
    User,
)
from app.domain.board import seat
from app.errors import ApiError
from app.modules.board.service import create_group, group_or_404
from app.modules.notifications.service import notify
from app.security.sessions import now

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
    upline_position = db.execute(
        select(GroupPosition).where(GroupPosition.user_id == upline_id)
    ).scalar_one_or_none()
    if upline_position is None or upline_position.status != "pending":
        return False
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
    maybe_auto_split(db, upline_position.group_id, actor=actor)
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


def create_gift(
    db: Session, *, group_id: uuid.UUID, giver_user_id: uuid.UUID, actor: uuid.UUID
) -> Gift:
    """Record a Spark's gift to the Legend of their board.

    The giver must be a Spark on this board and the recipient the Legend. A Spark
    has one open gift per board; creating a second is refused.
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
    amount = entry_amount(db, level.code)
    gift = Gift(
        group_id=group_id,
        giver_user_id=giver_user_id,
        recipient_user_id=legend.user_id,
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
        reason="Spark records a gift to the Legend",
        metadata={"group": str(group_id), "amount": amount},
    )
    notify(db, legend.user_id, "gift.pending", board=group.name)
    return gift


def confirm_gift(db: Session, gift_id: uuid.UUID, actor: uuid.UUID) -> Gift:
    """The Legend confirms a gift: "I received this amount from this person"."""
    gift = _gift_or_404(db, gift_id)
    if gift.status != "pending":
        raise ApiError(409, "Only a pending gift can be confirmed.")
    if gift.recipient_user_id != actor:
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
    # The gift is the Spark's welcome step: confirming it confirms their seat,
    # which may advance their upline and split the board - no staff action.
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
        maybe_advance_upline(db, gift.giver_user_id, actor=actor)
        maybe_auto_split(db, gift.group_id, actor=actor)
    return gift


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
    """Split one full side (or both sides) into successor board(s) at the next level.

    Per-branch progression:
    - Left:  2 -> 1, 4 -> 2, 5 -> 3, 8 -> 4, 9 -> 5, 10 -> 6, 11 -> 7
    - Right: 3 -> 1, 6 -> 2, 7 -> 3, 12 -> 4, 13 -> 5, 14 -> 6, 15 -> 7
    - Spark seats 8-15 on each new board start open.

    Once both sides of the original board have split and no seats remain occupied
    in the other branch, the old Legend (seat 1) steps down to Spark seat 8 on
    the first newly created board (`created[0]`) and the original board is
    archived. Otherwise the original board stays active with the Legend in place.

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
    levels = list(db.execute(select(CommunityLevel).order_by(CommunityLevel.code)).scalars())
    idx = next(i for i, lv in enumerate(levels) if lv.id == level.id)
    if idx == len(levels) - 1:
        raise ApiError(409, "Cannot split beyond the highest level.")
    next_level = levels[idx + 1]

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
    created: list[CommunityGroup] = []
    plans: list[tuple[SplitBranch, CommunityGroup, list[tuple[int, uuid.UUID]]]] = []
    for side in to_split:
        successor = create_group(
            db,
            name=f"{level.display_name} {side.title()}",
            level_code=next_level.code,
            actor=actor,
            reason="board split",
        )
        moves: list[tuple[int, uuid.UUID]] = []
        for old_seat, new_seat in BRANCH_PROMOTION[side]:
            uid = by_seat[old_seat].user_id
            assert uid is not None
            moves.append((new_seat, uid))
        created.append(successor)
        plans.append((side, successor, moves))
        if side == "left":
            group.left_split_at = split_time
        else:
            group.right_split_at = split_time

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
    legend_user_id = by_seat[1].user_id if archive_board else None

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

    for _side, successor, moves in plans:
        for new_seat, user_id in moves:
            _assign(db, successor.id, user_id, new_seat, actor, level, next_level)

    # Once both sides have split, the old Legend steps down to Spark seat 8 on
    # the first newly created board.
    if legend_user_id is not None:
        _assign(db, created[0].id, legend_user_id, 8, actor, level, next_level)

    if archive_board:
        group.status = "archived"

    metadata: dict[str, object] = {
        "old_group": str(group.id),
        "branches": list(to_split),
        "created_groups": [str(g.id) for g in created],
        "archived": archive_board,
        "old_level": level.code,
        "new_level": next_level.code,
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
    for gid in group_ids:
        if maybe_auto_split(db, gid, actor=None):
            splits += 1
    if splits:
        db.commit()
    return splits


def _assign(
    db: Session,
    group_id: uuid.UUID,
    user_id: uuid.UUID,
    seat_index: int,
    actor: uuid.UUID | None,
    old_level: CommunityLevel,
    new_level: CommunityLevel,
) -> None:
    """Seat a member on an existing GroupPosition and record a StatusEvent."""
    position = db.execute(
        select(GroupPosition).where(
            GroupPosition.group_id == group_id,
            GroupPosition.seat_index == seat_index,
        )
    ).scalar_one()
    position.user_id = user_id
    position.status = "confirmed"

    db.add(
        StatusEvent(
            subject_user_id=user_id,
            event_type="seat_change",
            old_status=old_level.code,
            new_status=new_level.code,
            actor_user_id=actor,
            reason=f"Board split: {old_level.display_name} -> {new_level.display_name}",
        )
    )
