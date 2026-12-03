"""Gifting-board mechanics: gifts, confirmations, disputes and the automatic board split.

The board is a 15-seat structure (see `app.domain.board`). Each Spark on the board
sends the Legend a gift for that level's entry amount; the Legend confirms each gift
when the money arrives, so a confirmation means "I received this amount from this
person". When all eight Sparks have confirmed gifts the board is full and the system
splits it into two new boards at the next level, moving Guides to Legend, Builders
to Guide and Sparks to Builder, without anyone acting.
"""

import uuid
from typing import Final, cast

from sqlalchemy import select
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

# Seat index ranges per role on a 15-seat board.
LEGEND_SEAT: Final = 1
GUIDE_SEATS: Final = (2, 3)
BUILDER_SEATS: Final = (4, 5, 6, 7)
SPARK_SEATS: Final = (8, 9, 10, 11, 12, 13, 14, 15)

# How many confirmed gifts make a board full (one per Spark).
FULL_BOARD_GIFTS: Final = 8


def _config_int(db: Session, key: str, default: int) -> int:
    row = db.get(AppConfig, key)
    value = row.value if row is not None else None
    return value if isinstance(value, int) else default


def entry_amount(db: Session, level_code: str) -> int:
    """The entry amount for a level, in cents (gifting-board brief §6)."""
    row = db.get(AppConfig, "gifting.entry_amounts")
    raw = row.value if row is not None else None
    amounts: dict[str, int] = {}
    if isinstance(raw, dict):
        for key, value in cast(dict[str, object], raw).items():
            if isinstance(value, int):
                amounts[key] = value
    amount = amounts.get(level_code)
    if not isinstance(amount, int) or amount <= 0:
        raise ApiError(422, "This level has no entry amount configured.")
    return amount


def gift_payment_hours(db: Session) -> int:
    return _config_int(db, "timers.gift_payment_hours", 24)


def advancement_hours(db: Session) -> int:
    return _config_int(db, "timers.advancement_hours", 1)


def _legend_of(db: Session, group_id: uuid.UUID) -> GroupPosition | None:
    return db.execute(
        select(GroupPosition).where(
            GroupPosition.group_id == group_id, GroupPosition.seat_index == LEGEND_SEAT
        )
    ).scalar_one_or_none()


def _gift_or_404(db: Session, gift_id: uuid.UUID) -> Gift:
    gift = db.get(Gift, gift_id)
    if gift is None:
        raise ApiError(404, "That gift wasn't found.")
    return gift


def create_gift(
    db: Session, *, group_id: uuid.UUID, giver_user_id: uuid.UUID, actor: uuid.UUID
) -> Gift:
    """Record a Spark's gift to the Legend of their board.

    The giver must be a Spark on this board and the recipient the Legend. A Spark
    has one gift per board; creating a second is refused.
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
    return gift


def dispute_gift(db: Session, gift_id: uuid.UUID, *, reason: str, actor: uuid.UUID) -> Gift:
    """Either party disputes a gift; an administrator later resolves it."""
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
    """An administrator resolves a dispute, marking the gift confirmed or void."""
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


def confirmed_gift_count(db: Session, group_id: uuid.UUID) -> int:
    return (
        db.execute(select(Gift).where(Gift.group_id == group_id, Gift.status == "confirmed"))
        .scalars()
        .all()
        .__len__()
    )


def board_is_full(db: Session, group_id: uuid.UUID) -> bool:
    """A board is full when all eight Sparks have confirmed gifts."""
    return confirmed_gift_count(db, group_id) >= FULL_BOARD_GIFTS


def split_board(
    db: Session, group_id: uuid.UUID, *, actor: uuid.UUID
) -> tuple[CommunityGroup, CommunityGroup]:
    """Split a full board into two new boards at the next level.

    Guides become the Legends of the two new boards, Builders become Guides and
    Sparks become Builders. The old board is archived. Runs as one transaction;
    no member is duplicated or left with two active seats.
    """
    group = group_or_404(db, group_id)
    if not board_is_full(db, group_id):
        raise ApiError(409, "This board isn't full yet.")
    level = db.get(CommunityLevel, group.level_id)
    assert level is not None
    next_level: CommunityLevel | None = db.scalar(
        select(CommunityLevel).where(CommunityLevel.sort_order == level.sort_order + 1)
    )
    if next_level is None:
        raise ApiError(409, "This is the final board; it can't split further.")

    positions = {
        p.seat_index: p
        for p in db.execute(
            select(GroupPosition).where(GroupPosition.group_id == group_id).with_for_update()
        ).scalars()
    }
    legend = positions[LEGEND_SEAT].user_id
    guides = [positions[i].user_id for i in GUIDE_SEATS]
    builders = [positions[i].user_id for i in BUILDER_SEATS]
    sparks = [positions[i].user_id for i in SPARK_SEATS]
    if any(u is None for u in guides + builders + sparks):
        raise ApiError(409, "This board has open seats; it can't split yet.")
    guides = [u for u in guides if u is not None]
    builders = [u for u in builders if u is not None]
    sparks = [u for u in sparks if u is not None]

    # Two new boards at the next level.
    left = _new_group(db, group, next_level, "left", actor)
    right = _new_group(db, group, next_level, "right", actor)

    # Guides -> Legends (seat 1 on each new board).
    _seat(db, left, LEGEND_SEAT, guides[0], actor, "board split")
    _seat(db, right, LEGEND_SEAT, guides[1], actor, "board split")
    # Builders -> Guides (seats 2-3 on each new board).
    _seat(db, left, 2, builders[0], actor, "board split")
    _seat(db, left, 3, builders[1], actor, "board split")
    _seat(db, right, 2, builders[2], actor, "board split")
    _seat(db, right, 3, builders[3], actor, "board split")
    # Sparks -> Builders (seats 4-7 on each new board).
    for i, spark in enumerate(sparks):
        target = left if i < 4 else right
        _seat(db, target, 4 + (i % 4), spark, actor, "board split")

    # Archive the old board and vacate its seats.
    group.status = "completed"
    for p in positions.values():
        p.user_id = None
        p.status = "open"
    if legend is not None:
        db.add(
            StatusEvent(
                subject_user_id=legend,
                event_type="board.completed",
                old_status=str(group.id),
                new_status=None,
                actor_user_id=actor,
                reason="Board completed and split",
            )
        )
        notify(db, legend, "board.completed", board=group.name)
    audit.record(
        db,
        actor=actor,
        action="board.split",
        target_type="group",
        target_id=group.id,
        reason="Board full; split into two successor boards",
        metadata={
            "level": level.code,
            "next_level": next_level.code,
            "left": str(left.id),
            "right": str(right.id),
        },
    )
    return left, right


def _new_group(
    db: Session,
    source: CommunityGroup,
    level: CommunityLevel,
    branch: str,
    actor: uuid.UUID,
) -> CommunityGroup:
    name = f"{source.name} {branch.title()}"
    return create_group(db, name=name, level_code=level.code, actor=actor, reason="board split")


def _seat(
    db: Session,
    group: CommunityGroup,
    seat_index: int,
    user_id: uuid.UUID,
    actor: uuid.UUID,
    reason: str,
) -> None:
    position = db.execute(
        select(GroupPosition).where(
            GroupPosition.group_id == group.id, GroupPosition.seat_index == seat_index
        )
    ).scalar_one()
    position.user_id = user_id
    position.status = "confirmed"
    position.assigned_at = now()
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
    notify(db, user_id, "group.assigned", board=group.name, role=seat(seat_index).role)
