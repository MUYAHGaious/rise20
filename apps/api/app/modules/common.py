"""Helpers shared by feature modules: references, cursors and in-app notifications."""

import base64
import uuid
from datetime import datetime
from typing import Final

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import CommunityGroup, CommunityLevel, User
from app.domain.initials import initials
from app.errors import ApiError
from app.schemas.common import GroupRef, LevelRef, MemberRef

FORMER_MEMBER: Final = "Former member"


def avatar_url(user: User) -> str | None:
    if user.account_status == "closed" or user.avatar_updated_at is None:
        return None
    return f"/api/v1/members/{user.id}/avatar?v={int(user.avatar_updated_at.timestamp())}"


def member_ref(user: User) -> MemberRef:
    name = FORMER_MEMBER if user.account_status == "closed" else user.display_name
    return MemberRef(
        member_id=user.id,
        display_name=name,
        initials=initials(name),
        avatar_url=avatar_url(user),
    )


def group_ref(db: Session, group: CommunityGroup) -> GroupRef:
    level = db.get(CommunityLevel, group.level_id)
    assert level is not None
    return GroupRef(
        id=group.id,
        name=group.name,
        level=LevelRef(code=level.code, display_name=level.display_name),
    )


def users_by_id(db: Session, ids: set[uuid.UUID]) -> dict[uuid.UUID, User]:
    if not ids:
        return {}
    return {u.id: u for u in db.execute(select(User).where(User.id.in_(ids))).scalars()}


# ---------------------------------------------------------------- cursors


def encode_cursor(created_at: datetime, row_id: uuid.UUID) -> str:
    return base64.urlsafe_b64encode(f"{created_at.isoformat()}|{row_id}".encode()).decode()


def decode_cursor(cursor: str | None) -> tuple[datetime, uuid.UUID] | None:
    if not cursor:
        return None
    try:
        stamp, row_id = base64.urlsafe_b64decode(cursor.encode()).decode().split("|", 1)
        return datetime.fromisoformat(stamp), uuid.UUID(row_id)
    except ValueError as exc:
        raise ApiError(
            422, "That page link isn't valid.", fields={"cursor": "Invalid cursor"}
        ) from exc


# ---------------------------------------------------------------- notifications

# Title and body per event type. Parameters fill the {placeholders}.
TEMPLATES: Final[dict[str, tuple[str, str]]] = {
    "account.verified": ("Email confirmed", "Thanks, your email address is confirmed."),
    "security.new_sign_in": (
        "New sign-in on a new device",
        "Your account was just signed in on {device} from {where}. If this wasn't you, change your password and sign out other devices in Profile.",
    ),
    "account.status": ("Account {status}", "Your account is now {status}. {reason}"),
    "group.assigned": ("You have a new position", "You were placed on {board} as a {role}."),
    "seat.confirmed": ("Your seat is confirmed", "The Legend confirmed you on {board}. Welcome!"),
    "group.vacated": ("Your position changed", "You are no longer seated on {board}."),
    "review.confirmed": ("{review} confirmed", "{by} confirmed “{review}” for you."),
    "review.declined": ("{review} declined", "{by} declined “{review}”. Reason: {reason}"),
    "level.updated": ("Your level changed", "You are now at {level}."),
    "moderation.outcome": ("A moderator took action", "{action}. Reason: {reason}"),
    "report.outcome": ("Your report was reviewed", "Thanks for reporting. Outcome: {outcome}."),
    "announcement": ("{title}", "{excerpt}"),
    "invitation.used": (
        "Your invitation was used",
        "Someone joined RISE 20 with one of your links.",
    ),
    "gift.pending": (
        "Incoming gift on {board}",
        "{giver} sent you a gift on {board}. Confirm receipt when it arrives.",
    ),
    "gift.confirmed": (
        "Your gift was confirmed",
        "The Legend on {board} confirmed your gift.",
    ),
    "board.completed": (
        "Your board is complete",
        "{board} is full and has been split into two new boards.",
    ),
    "board.split": (
        "Your side of the board split!",
        "You moved from {old_role} on {old_board} to {new_role} on {new_board} ({new_level}).",
    ),
    "board.upgrade_offer": (
        "{target_level} board unlocked!",
        "4 Sparks have gifted you on {from_board}. Join {target_board} ({target_level}) as a Spark while staying Legend on {from_board}.",
    ),
    "board.auto_joined": (
        "Auto-joined {target_level}!",
        "4 Sparks gifted you on {from_board}, so auto-join placed you on {target_board} ({target_level}). Complete your gift before the countdown ends.",
    ),
    "account.system_owned": (
        "Account taken over by RISE 20",
        "You did not join the unlocked {target_level} board within 24 hours after completing 4 Sparks on {board}. Your account is now owned by the system; contact support.",
    ),
    "seat.promoted_inward": (
        "You moved up a seat!",
        "Your gift on {board} was confirmed, moving you up to {role} (seat {seat}).",
    ),
    "board.legend_system_owned": (
        "Board Legend taken over by RISE 20",
        "{legend} on {board} missed the 24-hour deadline. Staff can now confirm remaining Sparks on that board.",
    ),
    "admin.system_legend_created": (
        "New system Legend created for {board}",
        "{member_name} was automatically created and seated as Legend on {board} ({level}). Open Members in Admin to edit their name, email, phone, WhatsApp, or password.",
    ),
}


class _Missing(dict[str, str]):
    def __missing__(self, key: str) -> str:
        return ""


def render(event_type: str, params: dict[str, str]) -> tuple[str, str]:
    title, body = TEMPLATES.get(event_type, ("Update", "You have a new update."))
    values = _Missing(params)
    return title.format_map(values), body.format_map(values).strip()
