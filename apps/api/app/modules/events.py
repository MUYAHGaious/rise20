"""Live updates over Server-Sent Events, and the background email sender.

The stream checks the database every few seconds for new chat messages on the
member's board and for unread notifications, and re-checks the member's
access every time (a suspended member stops receiving immediately). After a
reconnect the browser catches up with `GET /channels/{id}/messages?after_seq=`.
"""

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from contextlib import suppress
from typing import Final

from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker
from starlette.concurrency import run_in_threadpool

from app.config import get_settings
from app.db.models import ChatChannel, Notification
from app.db.session import get_engine
from app.mail.sender import get_mailer
from app.modules.board.gifting import sweep_ready_boards
from app.modules.board.service import seats_of
from app.modules.notifications.service import process_email_queue
from app.security.sessions import Member, resolve

log = logging.getLogger(__name__)
router = APIRouter(tags=["system"])

POLL_SECONDS: Final = 3.0
HEARTBEAT_EVERY: Final = 5  # polls between keep-alive comments
MAX_STREAM_SECONDS: Final = 30 * 60  # the browser reconnects after this


def _sessions() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def _snapshot(request: Request) -> tuple[bool, int, int]:
    """(still allowed, latest chat seq on the member's board, unread notifications)."""
    with _sessions()() as db:
        current = resolve(db, request)
        if current is None or current.user.account_status != "active":
            return False, 0, 0
        group_ids = [p.group_id for p in seats_of(db, current.user.id)]
        last_seq = 0
        if group_ids:
            last_seq = db.execute(
                select(func.coalesce(func.sum(ChatChannel.last_seq), 0)).where(
                    ChatChannel.group_id.in_(group_ids)
                )
            ).scalar_one()
        unread = db.execute(
            select(func.count())
            .select_from(Notification)
            .where(Notification.user_id == current.user.id, Notification.read_at.is_(None))
        ).scalar_one()
        return True, last_seq, unread


def _event(name: str, data: dict[str, object]) -> str:
    return f"event: {name}\ndata: {json.dumps(data)}\n\n"


@router.get("/events", operation_id="streamEvents", response_class=StreamingResponse)
async def stream_events(request: Request, current: Member) -> StreamingResponse:
    del current  # authentication only; every poll re-checks access

    async def events() -> AsyncIterator[str]:
        yield "retry: 5000\n\n"
        last: tuple[int, int] | None = None
        polls = 0
        elapsed = 0.0
        while elapsed < MAX_STREAM_SECONDS and not await request.is_disconnected():
            allowed, seq, unread = await run_in_threadpool(_snapshot, request)
            if not allowed:
                yield _event("signed_out", {})
                return
            if last is None or seq != last[0]:
                yield _event("chat", {"last_seq": seq})
            if last is None or unread != last[1]:
                yield _event("notifications", {"unread": unread})
            last = (seq, unread)
            polls += 1
            if polls % HEARTBEAT_EVERY == 0:
                yield ": keep-alive\n\n"
            await asyncio.sleep(POLL_SECONDS)
            elapsed += POLL_SECONDS

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


async def _email_loop() -> None:
    while True:
        try:
            with _sessions()() as db:
                await run_in_threadpool(process_email_queue, db, get_mailer())
        except Exception:
            log.exception("email queue run failed")
        try:
            with _sessions()() as db:
                await run_in_threadpool(sweep_ready_boards, db)
        except Exception:
            log.exception("board auto-split sweep failed")
        await asyncio.sleep(10)


class lifespan:
    """Starts the email sender alongside the API (not during tests)."""

    def __init__(self, _: FastAPI) -> None:
        self._task: asyncio.Task[None] | None = None

    async def __aenter__(self) -> None:
        if get_settings().environment != "test":
            self._task = asyncio.create_task(_email_loop())

    async def __aexit__(self, *_: object) -> None:
        if self._task is not None:
            self._task.cancel()
            with suppress(asyncio.CancelledError):
                await self._task
