"""Board chat, blocks and reports (PRD §13)."""

import uuid
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from app import audit
from app.db.models import (
    ChatChannel,
    ChatMessage,
    ChatReadState,
    ModerationAction,
    Report,
    User,
    UserBlock,
)
from app.errors import ApiError
from app.modules.board.service import seat_of, seats_of
from app.modules.common import member_ref, users_by_id
from app.schemas.chat import (
    BlockCreate,
    BlockList,
    ChannelList,
    ChannelOut,
    ChannelSettings,
    MessageCreate,
    MessageEdit,
    MessageOut,
    MessagePage,
    MessageQuery,
    MessageReportCreate,
    ReadMarker,
    ReportCreate,
    ReportOut,
)
from app.security import ratelimit
from app.security.sessions import STAFF, Db, Member, now

router = APIRouter(tags=["chat"])

# ---------------------------------------------------------------- access


def channel_for(db: Db, viewer: User, channel_id: uuid.UUID) -> ChatChannel:
    """A board's chat is open to that board's members and to staff (PRD §13, acceptance 8)."""
    channel = db.get(ChatChannel, channel_id)
    if channel is None:
        raise ApiError(404, "That chat wasn't found.")
    if viewer.role in STAFF:
        return channel
    if seat_of(db, viewer.id, channel.group_id) is None:
        raise ApiError(404, "That chat wasn't found.")
    return channel


def blocked_ids(db: Db, viewer_id: uuid.UUID) -> set[uuid.UUID]:
    return set(
        db.execute(
            select(UserBlock.blocked_user_id).where(UserBlock.blocker_user_id == viewer_id)
        ).scalars()
    )


def chat_restricted(db: Db, user_id: uuid.UUID) -> bool:
    """A moderator's active 'restrict chat' action stops the member from sending."""
    latest = db.execute(
        select(ModerationAction)
        .where(
            ModerationAction.target_user_id == user_id,
            ModerationAction.action.in_(("restrict_chat", "reactivate")),
        )
        .order_by(ModerationAction.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    if latest is None or latest.action != "restrict_chat":
        return False
    return latest.expires_at is None or latest.expires_at > now()


def message_out(m: ChatMessage, sender: User, viewer_id: uuid.UUID) -> MessageOut:
    visible = m.moderation_status == "visible"
    return MessageOut(
        id=m.id,
        seq=m.seq,
        client_message_id=m.client_message_id if m.sender_user_id == viewer_id else None,
        sender=member_ref(sender),
        body=m.body if visible else None,
        state=m.moderation_status,
        created_at=m.created_at,
        edited_at=m.edited_at,
    )


def channel_out(db: Db, channel: ChatChannel, viewer_id: uuid.UUID) -> ChannelOut:
    state = db.get(ChatReadState, (channel.id, viewer_id))
    last_read = state.last_read_seq if state else 0
    unread = db.execute(
        select(func.count())
        .select_from(ChatMessage)
        .where(
            ChatMessage.channel_id == channel.id,
            ChatMessage.seq > last_read,
            ChatMessage.sender_user_id != viewer_id,
            ChatMessage.moderation_status == "visible",
        )
    ).scalar_one()
    return ChannelOut(
        id=channel.id,
        group_id=channel.group_id,
        name=channel.name,
        unread=unread,
        muted=state.muted if state else False,
        last_seq=channel.last_seq,
    )


# ---------------------------------------------------------------- channels and messages


@router.get("/channels", response_model=ChannelList, operation_id="listChannels")
def list_channels(current: Member, db: Db) -> ChannelList:
    group_ids = [p.group_id for p in seats_of(db, current.user.id)]
    if not group_ids:
        return ChannelList(items=[])
    channels = list(
        db.execute(select(ChatChannel).where(ChatChannel.group_id.in_(group_ids))).scalars()
    )
    return ChannelList(items=[channel_out(db, ch, current.user.id) for ch in channels])


@router.get(
    "/channels/{channel_id}/messages", response_model=MessagePage, operation_id="listMessages"
)
def list_messages(
    channel_id: uuid.UUID, current: Member, db: Db, q: Annotated[MessageQuery, Query()]
) -> MessagePage:
    channel = channel_for(db, current.user, channel_id)
    stmt = select(ChatMessage).where(ChatMessage.channel_id == channel.id)
    hidden = blocked_ids(db, current.user.id)
    if hidden:
        stmt = stmt.where(ChatMessage.sender_user_id.not_in(hidden))
    if q.after_seq is not None:
        rows = list(
            db.execute(
                stmt.where(ChatMessage.seq > q.after_seq)
                .order_by(ChatMessage.seq)
                .limit(q.limit + 1)
            ).scalars()
        )
        more = len(rows) > q.limit
        rows = rows[: q.limit]
    else:
        if q.before_seq is not None:
            stmt = stmt.where(ChatMessage.seq < q.before_seq)
        rows = list(db.execute(stmt.order_by(ChatMessage.seq.desc()).limit(q.limit + 1)).scalars())
        more = len(rows) > q.limit
        rows = list(reversed(rows[: q.limit]))
    senders = users_by_id(db, {m.sender_user_id for m in rows})
    return MessagePage(
        items=[message_out(m, senders[m.sender_user_id], current.user.id) for m in rows],
        has_more=more,
    )


@router.post(
    "/channels/{channel_id}/messages",
    status_code=201,
    response_model=MessageOut,
    operation_id="sendMessage",
)
def send_message(channel_id: uuid.UUID, body: MessageCreate, current: Member, db: Db) -> MessageOut:
    channel = channel_for(db, current.user, channel_id)
    if current.user.role not in STAFF and seat_of(db, current.user.id, channel.group_id) is None:
        raise ApiError(403, "Only members of this board can post here.")
    if chat_restricted(db, current.user.id):
        raise ApiError(
            403,
            "A moderator has paused your chat access. Contact support if you think this is wrong.",
            code="chat_restricted",
        )
    ratelimit.enforce(db, f"chat:user:{current.user.id}", limit=20, window=timedelta(minutes=1))

    # A retried send with the same client id returns the first message instead of a duplicate.
    existing = db.execute(
        select(ChatMessage).where(
            ChatMessage.sender_user_id == current.user.id,
            ChatMessage.client_message_id == body.client_message_id,
        )
    ).scalar_one_or_none()
    if existing is not None:
        return message_out(existing, current.user, current.user.id)

    seq = db.execute(
        update(ChatChannel)
        .where(ChatChannel.id == channel.id)
        .values(last_seq=ChatChannel.last_seq + 1)
        .returning(ChatChannel.last_seq)
    ).scalar_one()
    message = ChatMessage(
        channel_id=channel.id,
        seq=seq,
        sender_user_id=current.user.id,
        client_message_id=body.client_message_id,
        body=body.body,
    )
    db.add(message)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        again = db.execute(
            select(ChatMessage).where(
                ChatMessage.sender_user_id == current.user.id,
                ChatMessage.client_message_id == body.client_message_id,
            )
        ).scalar_one()
        return message_out(again, current.user, current.user.id)
    state = db.get(ChatReadState, (channel.id, current.user.id))
    if state is None:
        db.add(ChatReadState(channel_id=channel.id, user_id=current.user.id, last_read_seq=seq))
    else:
        state.last_read_seq = max(state.last_read_seq, seq)
    db.commit()
    db.refresh(message)
    return message_out(message, current.user, current.user.id)


def _own_message(db: Db, viewer: User, message_id: uuid.UUID) -> ChatMessage:
    m = db.get(ChatMessage, message_id)
    if m is None:
        raise ApiError(404, "That message wasn't found.")
    channel_for(db, viewer, m.channel_id)
    if m.sender_user_id != viewer.id:
        raise ApiError(403, "You can only change your own messages.")
    return m


@router.patch("/messages/{message_id}", response_model=MessageOut, operation_id="editMessage")
def edit_message(message_id: uuid.UUID, body: MessageEdit, current: Member, db: Db) -> MessageOut:
    m = _own_message(db, current.user, message_id)
    if chat_restricted(db, current.user.id):
        raise ApiError(
            403,
            "A moderator has paused your chat access. Contact support if you think this is wrong.",
            code="chat_restricted",
        )
    ratelimit.enforce(db, f"chat:user:{current.user.id}", limit=20, window=timedelta(minutes=1))
    if m.moderation_status != "visible":
        raise ApiError(409, "That message can't be edited any more.")
    m.body = body.body
    m.edited_at = now()
    db.commit()
    return message_out(m, current.user, current.user.id)


@router.delete("/messages/{message_id}", status_code=204, operation_id="deleteMessage")
def delete_message(message_id: uuid.UUID, current: Member, db: Db) -> None:
    m = _own_message(db, current.user, message_id)
    m.moderation_status = "deleted"
    m.deleted_at = now()
    db.commit()


@router.post("/channels/{channel_id}/read", status_code=204, operation_id="markChannelRead")
def mark_read(channel_id: uuid.UUID, body: ReadMarker, current: Member, db: Db) -> None:
    channel = channel_for(db, current.user, channel_id)
    target = min(body.last_read_seq, channel.last_seq)
    state = db.get(ChatReadState, (channel.id, current.user.id))
    if state is None:
        db.add(ChatReadState(channel_id=channel.id, user_id=current.user.id, last_read_seq=target))
    else:
        state.last_read_seq = max(state.last_read_seq, target)  # only ever moves forward
        state.updated_at = now()
    db.commit()


@router.patch(
    "/channels/{channel_id}/settings",
    response_model=ChannelOut,
    operation_id="updateChannelSettings",
)
def channel_settings(
    channel_id: uuid.UUID, body: ChannelSettings, current: Member, db: Db
) -> ChannelOut:
    channel = channel_for(db, current.user, channel_id)
    state = db.get(ChatReadState, (channel.id, current.user.id))
    if state is None:
        db.add(ChatReadState(channel_id=channel.id, user_id=current.user.id, muted=body.muted))
    else:
        state.muted = body.muted
    db.commit()
    return channel_out(db, channel, current.user.id)


# ---------------------------------------------------------------- blocks and reports


@router.get("/blocks", response_model=BlockList, operation_id="listBlocks")
def list_blocks(current: Member, db: Db) -> BlockList:
    users = users_by_id(db, blocked_ids(db, current.user.id))
    return BlockList(items=[member_ref(u) for u in users.values()])


@router.post("/blocks", status_code=204, operation_id="blockMember")
def block_member(body: BlockCreate, current: Member, db: Db) -> None:
    if body.member_id == current.user.id:
        raise ApiError(
            422, "You can't block yourself.", fields={"member_id": "Choose another member."}
        )
    if db.get(User, body.member_id) is None:
        raise ApiError(404, "That member wasn't found.")
    if db.get(UserBlock, (current.user.id, body.member_id)) is None:
        db.add(UserBlock(blocker_user_id=current.user.id, blocked_user_id=body.member_id))
        db.commit()


@router.delete("/blocks/{member_id}", status_code=204, operation_id="unblockMember")
def unblock_member(member_id: uuid.UUID, current: Member, db: Db) -> None:
    row = db.get(UserBlock, (current.user.id, member_id))
    if row is None:
        raise ApiError(404, "You haven't blocked that member.")
    db.delete(row)
    db.commit()


def _file_report(
    db: Db,
    reporter: User,
    *,
    target_type: str,
    message: ChatMessage | None,
    user_id: uuid.UUID | None,
    category: str,
    details: str | None,
) -> ReportOut:
    ratelimit.enforce(db, f"report:user:{reporter.id}", limit=20, window=timedelta(hours=1))
    report = Report(
        reporter_user_id=reporter.id,
        target_type=target_type,
        target_message_id=message.id if message else None,
        target_user_id=user_id if user_id else (message.sender_user_id if message else None),
        category=category,
        details=details,
    )
    db.add(report)
    db.flush()
    audit.record(
        db,
        actor=reporter.id,
        action="report.create",
        target_type=target_type,
        target_id=report.target_message_id or report.target_user_id,
        metadata={"category": category},
    )
    db.commit()
    db.refresh(report)
    return ReportOut(id=report.id, status=report.status, created_at=report.created_at)  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]


@router.post(
    "/messages/{message_id}/report",
    status_code=201,
    response_model=ReportOut,
    operation_id="reportMessage",
)
def report_message(
    message_id: uuid.UUID, body: MessageReportCreate, current: Member, db: Db
) -> ReportOut:
    m = db.get(ChatMessage, message_id)
    if m is None:
        raise ApiError(404, "That message wasn't found.")
    channel_for(db, current.user, m.channel_id)
    return _file_report(
        db,
        current.user,
        target_type="message",
        message=m,
        user_id=None,
        category=body.category,
        details=body.details,
    )


@router.post("/reports", status_code=201, response_model=ReportOut, operation_id="createReport")
def create_report(body: ReportCreate, current: Member, db: Db) -> ReportOut:
    if body.target_type == "message":
        m = db.get(ChatMessage, body.target_id)
        if m is None:
            raise ApiError(404, "That message wasn't found.")
        channel_for(db, current.user, m.channel_id)
        return _file_report(
            db,
            current.user,
            target_type="message",
            message=m,
            user_id=None,
            category=body.category,
            details=body.details,
        )
    if db.get(User, body.target_id) is None:
        raise ApiError(404, "That member wasn't found.")
    return _file_report(
        db,
        current.user,
        target_type="user",
        message=None,
        user_id=body.target_id,
        category=body.category,
        details=body.details,
    )
