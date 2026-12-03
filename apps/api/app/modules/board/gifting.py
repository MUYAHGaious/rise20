"""Board split mechanics.

The board is a 15-seat structure (see `app.domain.board`). When a board is full
an administrator splits it into two new boards at the next level, moving Guides
to Legend, Builders to Guide and Sparks to Builder, without anyone acting.
"""

import uuid
from typing import Final

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app import audit
from app.db.models import (
    CommunityGroup,
    CommunityLevel,
    GroupPosition,
    StatusEvent,
)
from app.errors import ApiError
from app.modules.board.service import create_group, group_or_404

# The four progression stages, in order (gifting-board brief §4).
STAGES: Final = ("spark", "builder", "guide", "legend")

# Seat index ranges per role on a 15-seat board (1-based).
LEGEND_SEATS: Final = (1,)
GUIDE_SEATS: Final = (2, 3)
BUILDER_SEATS: Final = (4, 5, 6, 7)
SPARK_SEATS: Final = (8, 9, 10, 11, 12, 13, 14, 15)

# How many seats per role on a new board.
NEW_GUIDE_SEATS: Final = 2
NEW_BUILDER_SEATS: Final = 4
NEW_SPARK_SEATS: Final = 8


def split_board(
    db: Session, group_id: uuid.UUID, *, actor: uuid.UUID
) -> tuple[CommunityGroup, CommunityGroup]:
    """Split a full board into two successor boards at the next level.

    Progression:
    - Old Guides (seats 2-3) → new Legends (seat 1 on each new board)
    - Old Builders (seats 4-7) → new Guides (seats 2-3 on each new board)
    - Old Sparks (seats 8-15) → new Builders (seats 4-7 on each new board)
    - New Spark seats (8-15) are open

    Returns the left and right successor groups.
    """
    group = group_or_404(db, group_id)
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
        ).scalars()
    )
    if any(p.user_id is None for p in positions):
        raise ApiError(409, "Only a full board can be split.")

    left = create_group(
        db,
        name=f"{level.display_name} Left",
        level_code=next_level.code,
        actor=actor,
        reason="board split",
    )
    right = create_group(
        db,
        name=f"{level.display_name} Right",
        level_code=next_level.code,
        actor=actor,
        reason="board split",
    )

    # Collect members by their old role, keeping user_id for later.
    old_guides = [
        (p.seat_index, p.user_id)
        for p in positions
        if p.seat_index in GUIDE_SEATS and p.user_id is not None
    ]
    old_builders = [
        (p.seat_index, p.user_id)
        for p in positions
        if p.seat_index in BUILDER_SEATS and p.user_id is not None
    ]
    old_sparks = [
        (p.seat_index, p.user_id)
        for p in positions
        if p.seat_index in SPARK_SEATS and p.user_id is not None
    ]

    # Vacate all occupied seats on the old board so the uniqueness constraint
    # (one seat per member) is satisfied before we assign new seats. The flush
    # makes those releases visible before the new assignments are inserted.
    for pos in positions:
        if pos.user_id is not None:
            pos.user_id = None
            pos.status = "open"
    db.flush()

    # Assign old Guides → new Legends (one per board).
    for i, (_seat, user_id) in enumerate(old_guides):
        target = left if i == 0 else right
        _assign(db, target.id, user_id, 1, actor, level, next_level)

    # Assign old Builders → new Guides (2 per board).
    for i, (_seat, user_id) in enumerate(old_builders):
        target = left if i < NEW_GUIDE_SEATS else right
        new_seat = 2 + (i % NEW_GUIDE_SEATS)
        _assign(db, target.id, user_id, new_seat, actor, level, next_level)

    # Assign old Sparks → new Builders (4 per board).
    for i, (_seat, user_id) in enumerate(old_sparks):
        target = left if i < NEW_BUILDER_SEATS else right
        new_seat = 4 + (i % NEW_BUILDER_SEATS)
        _assign(db, target.id, user_id, new_seat, actor, level, next_level)

    # Mark the old board as archived.
    group.status = "archived"

    audit.record(
        db,
        actor=actor,
        action="board.split",
        target_type="community_group",
        target_id=group.id,
        reason=f"Split into {left.id} and {right.id}",
        metadata={
            "old_group": str(group.id),
            "left_group": str(left.id),
            "right_group": str(right.id),
            "old_level": level.code,
            "new_level": next_level.code,
        },
    )

    return left, right


def maybe_auto_split(db: Session, group_id: uuid.UUID, *, actor: uuid.UUID) -> bool:
    """Split the board on its own once every Spark seat is confirmed.

    Returns True when the split happened. A board that is not ready (a Spark
    still pending or declined, or an open seat the split could not move) is
    left alone, so this is safe to call after every confirmation.
    """
    group = db.get(CommunityGroup, group_id)
    if group is None or group.status != "active":
        return False
    unready = db.execute(
        select(func.count())
        .select_from(GroupPosition)
        .where(
            GroupPosition.group_id == group_id,
            or_(
                and_(GroupPosition.seat_index.in_(SPARK_SEATS), GroupPosition.status != "confirmed"),
                GroupPosition.user_id.is_(None),
            ),
        )
    ).scalar_one()
    if unready > 0:
        return False
    try:
        split_board(db, group_id, actor=actor)
    except ApiError:
        return False  # e.g. already at the highest level: nothing to split into
    return True


def _assign(
    db: Session,
    group_id: uuid.UUID,
    user_id: uuid.UUID,
    seat_index: int,
    actor: uuid.UUID,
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
