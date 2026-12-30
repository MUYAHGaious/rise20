"""Invitations, announcements, the member directory, support and display labels."""

import uuid
from datetime import timedelta
from typing import Annotated, Literal, cast

from fastapi import APIRouter, Query, Request
from sqlalchemy import and_, func, or_, select

from app import audit
from app.config import get_settings
from app.db.models import (
    Announcement,
    AppConfig,
    CommunityLevel,
    Invitation,
    ProfilePrivacy,
    SupportRequest,
    User,
)
from app.domain.initials import initials
from app.errors import ApiError
from app.modules.common import avatar_url, decode_cursor, encode_cursor
from app.schemas.common import CursorQuery, LevelRef
from app.schemas.community import (
    AnnouncementOut,
    AnnouncementPage,
    DirectoryEntry,
    DirectoryPage,
    DirectoryQuery,
    InvitationCheck,
    InvitationCreated,
    InvitationOut,
    InvitationPage,
    Labels,
    SupportRequestCreate,
    SupportRequestList,
    SupportRequestOut,
)
from app.security import ratelimit
from app.security.sessions import Db, Member, now, resolve
from app.security.tokens import hash_token, new_token

router = APIRouter()

# ---------------------------------------------------------------- invitations (PRD §12)


def invitation_status(inv: Invitation) -> Literal["active", "used", "expired", "revoked"]:
    if inv.revoked_at is not None:
        return "revoked"
    if inv.used_at is not None:
        return "used"
    if inv.expires_at <= now():
        return "expired"
    return "active"


def invitation_out(inv: Invitation) -> InvitationOut:
    return InvitationOut(
        id=inv.id,
        status=invitation_status(inv),
        created_at=inv.created_at,
        expires_at=inv.expires_at,
        used_at=inv.used_at,
        revoked_at=inv.revoked_at,
    )


def _expiry_hours(db: Db) -> int:
    row = db.get(AppConfig, "invitations.expiry_hours")
    try:
        return (
            max(1, min(72, int(row.value))) if row is not None else get_settings().invitation_hours
        )
    except TypeError, ValueError:
        return get_settings().invitation_hours


@router.post(
    "/invitations",
    status_code=201,
    response_model=InvitationCreated,
    operation_id="createInvitation",
    tags=["invitations"],
)
def create_invitation(current: Member, db: Db) -> InvitationCreated:
    """A single-use link that expires after 6 hours. The link is shown once; only its hash is stored."""
    ratelimit.enforce(db, f"invite:user:{current.user.id}", limit=20, window=timedelta(days=1))
    raw, token_hash = new_token()
    inv = Invitation(
        inviter_user_id=current.user.id,
        token_hash=token_hash,
        expires_at=now() + timedelta(hours=_expiry_hours(db)),
    )
    db.add(inv)
    db.flush()
    audit.record(
        db,
        actor=current.user.id,
        action="invitation.create",
        target_type="invitation",
        target_id=inv.id,
    )
    db.commit()
    db.refresh(inv)
    return InvitationCreated(
        id=inv.id, url=f"{get_settings().public_origin}/join?token={raw}", expires_at=inv.expires_at
    )


@router.get(
    "/invitations",
    response_model=InvitationPage,
    operation_id="listInvitations",
    tags=["invitations"],
)
def list_invitations(current: Member, db: Db, q: Annotated[CursorQuery, Query()]) -> InvitationPage:
    stmt = select(Invitation).where(Invitation.inviter_user_id == current.user.id)
    after = decode_cursor(q.cursor)
    if after:
        stmt = stmt.where(
            or_(
                Invitation.created_at < after[0],
                and_(Invitation.created_at == after[0], Invitation.id < after[1]),
            )
        )
    rows = list(
        db.execute(
            stmt.order_by(Invitation.created_at.desc(), Invitation.id.desc()).limit(q.limit + 1)
        ).scalars()
    )
    more = len(rows) > q.limit
    rows = rows[: q.limit]
    return InvitationPage(
        items=[invitation_out(i) for i in rows],
        next_cursor=encode_cursor(rows[-1].created_at, rows[-1].id) if more and rows else None,
    )


@router.post(
    "/invitations/{invitation_id}/revoke",
    response_model=InvitationOut,
    operation_id="revokeInvitation",
    tags=["invitations"],
)
def revoke_invitation(invitation_id: uuid.UUID, current: Member, db: Db) -> InvitationOut:
    inv = db.get(Invitation, invitation_id)
    if inv is None or inv.inviter_user_id != current.user.id:
        raise ApiError(404, "That link wasn't found.")
    if invitation_status(inv) != "active":
        raise ApiError(409, "That link can no longer be revoked.")
    inv.revoked_at = now()
    audit.record(
        db,
        actor=current.user.id,
        action="invitation.revoke",
        target_type="invitation",
        target_id=inv.id,
    )
    db.commit()
    return invitation_out(inv)


@router.get(
    "/invitations/check/{token}",
    response_model=InvitationCheck,
    operation_id="checkInvitation",
    tags=["invitations"],
)
def check_invitation(token: str, request: Request, db: Db) -> InvitationCheck:
    """Tells the sign-up page whether a link still works. Never uses the link up."""
    ip = ratelimit.client_ip(
        request.headers.get("x-forwarded-for"), request.client.host if request.client else None
    )
    ratelimit.enforce(db, f"invite-check:ip:{ip}", limit=60, window=timedelta(minutes=15))
    inv = db.execute(
        select(Invitation).where(Invitation.token_hash == hash_token(token))
    ).scalar_one_or_none()
    if inv is None or invitation_status(inv) != "active":
        return InvitationCheck(valid=False, expires_at=None)
    return InvitationCheck(valid=True, expires_at=inv.expires_at)


# ---------------------------------------------------------------- announcements


@router.get(
    "/announcements",
    response_model=AnnouncementPage,
    operation_id="listAnnouncements",
    tags=["community"],
)
def list_announcements(
    current: Member, db: Db, q: Annotated[CursorQuery, Query()]
) -> AnnouncementPage:
    stmt = select(Announcement).where(Announcement.published_at.is_not(None))
    after = decode_cursor(q.cursor)
    if after:
        stmt = stmt.where(
            or_(
                Announcement.published_at < after[0],
                and_(Announcement.published_at == after[0], Announcement.id < after[1]),
            )
        )
    rows = list(
        db.execute(
            stmt.order_by(Announcement.published_at.desc(), Announcement.id.desc()).limit(
                q.limit + 1
            )
        ).scalars()
    )
    more = len(rows) > q.limit
    rows = rows[: q.limit]
    return AnnouncementPage(
        items=[
            AnnouncementOut(id=a.id, title=a.title, body=a.body, published_at=a.published_at)
            for a in rows
            if a.published_at
        ],
        next_cursor=encode_cursor(rows[-1].published_at, rows[-1].id)
        if more and rows and rows[-1].published_at
        else None,
    )


# ---------------------------------------------------------------- directory


@router.get(
    "/directory", response_model=DirectoryPage, operation_id="searchDirectory", tags=["community"]
)
def search_directory(
    current: Member, db: Db, q: Annotated[DirectoryQuery, Query()]
) -> DirectoryPage:
    """Only members who chose to be listed appear (PRD §5)."""
    stmt = (
        select(User, ProfilePrivacy)
        .join(ProfilePrivacy, ProfilePrivacy.user_id == User.id)
        .where(ProfilePrivacy.directory_listed, User.account_status == "active")
    )
    if q.q:
        stmt = stmt.where(func.lower(User.display_name).contains(q.q.lower()))
    after = decode_cursor(q.cursor)
    if after:
        stmt = stmt.where(
            or_(User.created_at < after[0], and_(User.created_at == after[0], User.id < after[1]))
        )
    rows = list(
        db.execute(stmt.order_by(User.created_at.desc(), User.id.desc()).limit(q.limit + 1)).all()
    )
    more = len(rows) > q.limit
    rows = rows[: q.limit]
    levels = {lvl.id: lvl for lvl in db.execute(select(CommunityLevel)).scalars()}
    items: list[DirectoryEntry] = []
    for user, privacy in rows:
        lvl = levels.get(user.current_level_id) if user.current_level_id else None
        items.append(
            DirectoryEntry(
                member_id=user.id,
                display_name=user.display_name,
                initials=initials(user.display_name),
                avatar_url=avatar_url(user),
                level=LevelRef(code=lvl.code, display_name=lvl.display_name) if lvl else None,
                country=user.country if privacy.country_visibility == "members" else None,
            )
        )
    last = rows[-1][0] if rows else None
    return DirectoryPage(
        items=items, next_cursor=encode_cursor(last.created_at, last.id) if more and last else None
    )


# ---------------------------------------------------------------- support


def support_out(r: SupportRequest) -> SupportRequestOut:
    return SupportRequestOut.model_validate(r)


@router.post(
    "/support/requests",
    status_code=201,
    response_model=SupportRequestOut,
    operation_id="createSupportRequest",
    tags=["support"],
)
def create_support_request(
    body: SupportRequestCreate, request: Request, db: Db
) -> SupportRequestOut:
    """Open to visitors too (for example someone refused at sign-up), so it is rate-limited by address."""
    ip = ratelimit.client_ip(
        request.headers.get("x-forwarded-for"), request.client.host if request.client else None
    )
    ratelimit.enforce(db, f"support:ip:{ip}", limit=5, window=timedelta(hours=1))
    signed_in = resolve(db, request)
    user = signed_in.user if signed_in else None
    if user is None and not body.contact_email:
        raise ApiError(
            422,
            "Add an email address so we can reply.",
            fields={"contact_email": "Add an email address so we can reply."},
        )
    r = SupportRequest(
        user_id=user.id if user else None,
        contact_email=None if user else body.contact_email,
        category=body.category,
        subject=body.subject,
        body=body.body,
    )
    db.add(r)
    db.commit()
    db.refresh(r)
    return support_out(r)


@router.get(
    "/support/requests",
    response_model=SupportRequestList,
    operation_id="listMySupportRequests",
    tags=["support"],
)
def my_support_requests(current: Member, db: Db) -> SupportRequestList:
    rows = db.execute(
        select(SupportRequest)
        .where(SupportRequest.user_id == current.user.id)
        .order_by(SupportRequest.created_at.desc())
        .limit(50)
    ).scalars()
    return SupportRequestList(items=[support_out(r) for r in rows])


# ---------------------------------------------------------------- labels


@router.get("/config/labels", response_model=Labels, operation_id="getLabels", tags=["system"])
def labels(db: Db) -> Labels:
    def get(key: str) -> dict[str, str]:
        row = db.get(AppConfig, key)
        value: object = row.value if row is not None else None
        if not isinstance(value, dict):
            return {}
        return {str(k): str(v) for k, v in cast("dict[object, object]", value).items()}

    return Labels(
        roles=get("labels.roles"),
        levels=get("labels.levels"),
        seat_statuses=get("labels.seat_statuses"),
    )
