"""Administration console (PRD §16). Least privilege; every change carries a reason and is audited."""

import uuid
from datetime import timedelta
from typing import Annotated, Any, Final, cast

from fastapi import APIRouter, Query
from sqlalchemy import and_, func, or_, select, text, update
from sqlalchemy.orm import Session

from app import audit
from app.db.models import (
    AccountClosureRequest,
    Announcement,
    AppConfig,
    AssignmentProposal,
    AuditLog,
    ChatMessage,
    CommunityGroup,
    CommunityLevel,
    EmailDelivery,
    GroupPosition,
    GroupReviewer,
    Invitation,
    ModerationAction,
    ProfilePrivacy,
    RateLimit,
    Report,
    ReviewType,
    SignupDevice,
    StatusEvent,
    StatusReview,
    SupportRequest,
    User,
    UserAvatar,
    UserContact,
)
from app.domain.board import seat
from app.domain.initials import initials
from app.errors import ApiError
from app.modules.auth.router import confirm_account
from app.modules.board.gifting import (
    ensure_board_system_legend,
    is_managed_system_account,
    maybe_auto_split,
    seat_board_legend,
)
from app.modules.board.service import apply_assignment, create_group, seat_of, seats_of
from app.modules.common import decode_cursor, encode_cursor, group_ref, member_ref, users_by_id
from app.modules.community.router import invitation_status
from app.modules.notifications.service import notify
from app.modules.profile.views import level_ref
from app.schemas import admin as a
from app.schemas.board import ReviewType as ReviewTypeOut
from app.schemas.common import CursorQuery, MemberRef
from app.security.crypto import encrypt, lookup_hash
from app.security.passwords import hash_password, password_problem
from app.security.phones import normalise_phone
from app.security.sessions import Admin, Db, Staff, SuperAdmin, now, revoke_all

router = APIRouter(prefix="/admin", tags=["admin"])

# ---------------------------------------------------------------- helpers


def _page_filter(stmt: Any, column_time: Any, column_id: Any, cursor: str | None) -> Any:
    after = decode_cursor(cursor)
    if after:
        stmt = stmt.where(
            or_(column_time < after[0], and_(column_time == after[0], column_id < after[1]))
        )
    return stmt


def _ref(users: dict[uuid.UUID, User], user_id: uuid.UUID | None) -> MemberRef | None:
    if user_id is None:
        return None
    user = users.get(user_id)
    return member_ref(user) if user is not None else None


RANK: Final = {"member": 0, "moderator": 1, "administrator": 2, "super_administrator": 3}


def _require_outranks(actor: User, target: User) -> None:
    """Staff act only on accounts below their own level; a super administrator may act on anyone."""
    if actor.id == target.id:
        raise ApiError(403, "You can't do this to your own account.")
    if actor.role != "super_administrator" and RANK[target.role] >= RANK[actor.role]:
        raise ApiError(403, "You can only act on accounts below your own access level.")


def _user_or_404(db: Session, member_id: uuid.UUID) -> User:
    user = db.get(User, member_id)
    if user is None:
        raise ApiError(404, "That member wasn't found.")
    return user


def _member_row(
    db: Session, user: User, *, created_by_admin: bool | None = None
) -> a.AdminMemberRow:
    mine = seat_of(db, user.id)
    group = db.get(CommunityGroup, mine.group_id) if mine else None
    is_managed = (
        created_by_admin if created_by_admin is not None else is_managed_system_account(db, user.id)
    )
    return a.AdminMemberRow(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        initials=initials(user.display_name),
        email=user.email,
        role=user.role,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
        account_status=user.account_status,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
        email_verified=user.email_verified_at is not None,
        level=level_ref(db, user.current_level_id),
        group=group_ref(db, group) if group else None,
        created_by_admin=is_managed,
        created_at=user.created_at,
    )


def _is_admin_created_member(db: Session, user_id: uuid.UUID) -> bool:
    """True only when this account was created by an administrator or automatically by the system."""
    return is_managed_system_account(db, user_id)


def _member_detail(db: Session, user: User) -> a.AdminMemberDetail:
    row = _member_row(db, user)
    mine = seat_of(db, user.id)
    events = list(
        db.execute(
            select(StatusEvent)
            .where(StatusEvent.subject_user_id == user.id)
            .order_by(StatusEvent.created_at.desc())
            .limit(20)
        ).scalars()
    )
    actors = users_by_id(db, {e.actor_user_id for e in events if e.actor_user_id})
    reports = db.execute(
        select(func.count())
        .select_from(Report)
        .where(Report.target_user_id == user.id, Report.status == "open")
    ).scalar_one()
    return a.AdminMemberDetail(
        **row.model_dump(),
        country=user.country,
        seat_index=mine.seat_index if mine else None,
        open_reports_about=reports,
        recent_status_events=[
            a.StatusEventOut(
                event_type=e.event_type,
                old_status=e.old_status,
                new_status=e.new_status,
                actor=_ref(actors, e.actor_user_id),
                reason=e.reason,
                created_at=e.created_at,
            )
            for e in events
        ],
    )


# ---------------------------------------------------------------- overview


@router.get("/overview", response_model=a.AdminOverview, operation_id="adminOverview")
def overview(current: Staff, db: Db) -> a.AdminOverview:
    def count(stmt: Any) -> int:
        return int(db.execute(stmt).scalar_one())

    users = select(func.count()).select_from(User)
    filled = count(
        select(func.count())
        .select_from(GroupPosition)
        .join(CommunityGroup)
        .where(GroupPosition.user_id.is_not(None), CommunityGroup.status == "active")
    )
    active_groups = count(
        select(func.count()).select_from(CommunityGroup).where(CommunityGroup.status == "active")
    )
    broken = db.execute(text("SELECT verify_audit_chain()")).scalar_one()
    return a.AdminOverview(
        accounts=a.AccountCounts(
            registered=count(users),
            verified=count(users.where(User.email_verified_at.is_not(None))),
            active=count(users.where(User.account_status == "active")),
            suspended=count(users.where(User.account_status == "suspended")),
        ),
        groups=a.GroupCounts(
            active_groups=active_groups, seats_filled=filled, seats_total=active_groups * 15
        ),
        open_reports=count(select(func.count()).select_from(Report).where(Report.status == "open")),
        pending_reviews=count(
            select(func.count()).select_from(StatusReview).where(StatusReview.status == "pending")
        ),
        pending_proposals=count(
            select(func.count())
            .select_from(AssignmentProposal)
            .where(AssignmentProposal.status == "pending")
        ),
        pending_closures=count(
            select(func.count())
            .select_from(AccountClosureRequest)
            .where(AccountClosureRequest.status == "pending")
        ),
        open_support_requests=count(
            select(func.count())
            .select_from(SupportRequest)
            .where(SupportRequest.status != "resolved")
        ),
        email=a.EmailCounts(
            queued=count(
                select(func.count())
                .select_from(EmailDelivery)
                .where(EmailDelivery.status == "queued")
            ),
            failed_last_24h=count(
                select(func.count())
                .select_from(EmailDelivery)
                .where(
                    EmailDelivery.status == "failed",
                    EmailDelivery.created_at > now() - timedelta(days=1),
                )
            ),
        ),
        audit_chain_intact=broken is None,
        database_ok=True,
    )


# ---------------------------------------------------------------- members


@router.get("/members", response_model=a.AdminMemberPage, operation_id="adminListMembers")
def list_members(
    current: Staff, db: Db, q: Annotated[a.AdminMemberQuery, Query()]
) -> a.AdminMemberPage:
    stmt = select(User)
    if q.q:
        like = q.q.lower()
        stmt = stmt.where(
            or_(
                func.lower(User.display_name).contains(like),
                func.lower(User.username).contains(like),
                func.lower(User.email).contains(like),
            )
        )
    if q.status:
        stmt = stmt.where(User.account_status == q.status)
    if q.role:
        stmt = stmt.where(User.role == q.role)
    stmt = _page_filter(stmt, User.created_at, User.id, q.cursor)
    rows = list(
        db.execute(
            stmt.order_by(User.created_at.desc(), User.id.desc()).limit(q.limit + 1)
        ).scalars()
    )
    more = len(rows) > q.limit
    rows = rows[: q.limit]
    managed_ids: set[str | None] = set()
    if rows:
        managed_ids = set(
            db.execute(
                select(AuditLog.target_id).where(
                    AuditLog.action == "member.create",
                    AuditLog.target_type == "user",
                    AuditLog.target_id.in_([str(u.id) for u in rows]),
                )
            ).scalars()
        )
    return a.AdminMemberPage(
        items=[_member_row(db, u, created_by_admin=str(u.id) in managed_ids) for u in rows],
        next_cursor=encode_cursor(rows[-1].created_at, rows[-1].id) if more and rows else None,
    )


@router.post(
    "/members",
    status_code=201,
    response_model=a.AdminMemberDetail,
    operation_id="adminCreateMember",
)
def create_member(body: a.AdminMemberCreate, current: Admin, db: Db) -> a.AdminMemberDetail:
    """Create a verified active member account manually (e.g. a house/founder Legend)."""
    fields: dict[str, str] = {}
    problem = password_problem(body.password, username=body.username, email=str(body.email))
    if problem:
        fields["password"] = problem

    email_str = str(body.email).strip().lower()
    if (
        db.execute(select(User.id).where(func.lower(User.email) == email_str)).scalar_one_or_none()
        is not None
    ):
        fields["email"] = "An account already uses that email address."
    if (
        db.execute(
            select(User.id).where(func.lower(User.username) == body.username.lower())
        ).scalar_one_or_none()
        is not None
    ):
        fields["username"] = "That username is taken. Try another."

    phone_e164: str | None = None
    if body.phone and body.phone.strip():
        phone_e164 = normalise_phone(body.phone.strip(), body.country)
        if phone_e164 is None:
            fields["phone"] = "Enter a valid phone number, like +237 6XX XX XX XX."
        else:
            existing_phone = db.execute(
                select(UserContact.user_id).where(
                    UserContact.phone_lookup == lookup_hash(phone_e164, "phone")
                )
            ).scalar_one_or_none()
            if existing_phone is not None:
                fields["phone"] = "This phone number is already used by another account."

    wa_e164: str | None = None
    if body.whatsapp and body.whatsapp.strip():
        wa_e164 = normalise_phone(body.whatsapp.strip(), body.country)
        if wa_e164 is None:
            fields["whatsapp"] = "Enter a valid WhatsApp number, like +237 6XX XX XX XX."

    target_group: CommunityGroup | None = None
    if body.legend_group_id is not None:
        target_group = db.get(CommunityGroup, body.legend_group_id)
        if target_group is None:
            fields["legend_group_id"] = "That board wasn't found."
        elif target_group.status != "active":
            fields["legend_group_id"] = "Choose an active board."

    level: CommunityLevel | None = None
    if target_group is not None:
        level = db.get(CommunityLevel, target_group.level_id)
    elif body.level_code:
        level = db.execute(
            select(CommunityLevel).where(
                CommunityLevel.code == body.level_code, CommunityLevel.active
            )
        ).scalar_one_or_none()
        if level is None:
            fields["level_code"] = "Unknown level."
    else:
        level = db.execute(
            select(CommunityLevel).where(CommunityLevel.code == "GENESIS")
        ).scalar_one_or_none()

    if fields:
        raise ApiError(422, "Some fields need attention.", fields=fields)

    user = User(
        username=body.username,
        display_name=body.display_name.strip(),
        email=email_str,
        country=body.country,
        password_hash=hash_password(body.password),
        account_status="active",
        email_verified_at=now(),
        current_level_id=level.id if level is not None else None,
    )
    db.add(user)
    db.flush()
    db.add(ProfilePrivacy(user_id=user.id))
    if phone_e164 is not None or wa_e164 is not None:
        db.add(
            UserContact(
                user_id=user.id,
                phone_ciphertext=encrypt(phone_e164) if phone_e164 is not None else None,
                phone_lookup=lookup_hash(phone_e164, "phone") if phone_e164 is not None else None,
                whatsapp_ciphertext=encrypt(wa_e164) if wa_e164 is not None else None,
            )
        )
    audit.record(
        db,
        actor=current.user.id,
        action="member.create",
        target_type="user",
        target_id=user.id,
        reason=body.reason,
        metadata={
            "email": email_str,
            "legend_group": str(body.legend_group_id) if body.legend_group_id else None,
        },
    )
    db.flush()

    if target_group is not None:
        seat_board_legend(
            db,
            group_id=target_group.id,
            member_id=user.id,
            displace_existing_legend=body.displace_existing_legend,
            actor=current.user.id,
            reason=body.reason,
        )
    db.commit()
    return _member_detail(db, user)


@router.get(
    "/members/{member_id}", response_model=a.AdminMemberDetail, operation_id="adminGetMember"
)
def get_member(member_id: uuid.UUID, current: Staff, db: Db) -> a.AdminMemberDetail:
    return _member_detail(db, _user_or_404(db, member_id))


@router.patch(
    "/members/{member_id}",
    response_model=a.AdminMemberDetail,
    operation_id="adminUpdateMember",
)
def update_member(
    member_id: uuid.UUID, body: a.AdminMemberUpdate, current: Admin, db: Db
) -> a.AdminMemberDetail:
    """Edit credentials/details strictly for accounts created by an administrator."""
    user = _user_or_404(db, member_id)
    _require_outranks(current.user, user)
    if not _is_admin_created_member(db, user.id):
        raise ApiError(
            403,
            "Only accounts created by an administrator can have their credentials edited here.",
        )

    fields: dict[str, str] = {}
    new_country = body.country if body.country is not None else user.country
    new_username = body.username if body.username is not None else user.username
    new_email = str(body.email).strip().lower() if body.email is not None else user.email.lower()

    if (
        body.email is not None
        and new_email != user.email.lower()
        and db.execute(
            select(User.id).where(func.lower(User.email) == new_email, User.id != user.id)
        ).scalar_one_or_none()
        is not None
    ):
        fields["email"] = "An account already uses that email address."

    if (
        body.username is not None
        and body.username.lower() != user.username.lower()
        and db.execute(
            select(User.id).where(
                func.lower(User.username) == body.username.lower(), User.id != user.id
            )
        ).scalar_one_or_none()
        is not None
    ):
        fields["username"] = "That username is taken. Try another."

    if body.password is not None:
        problem = password_problem(body.password, username=new_username, email=new_email)
        if problem:
            fields["password"] = problem

    phone_e164: str | None = None
    if body.phone is not None and body.phone.strip():
        phone_e164 = normalise_phone(body.phone.strip(), new_country)
        if phone_e164 is None:
            fields["phone"] = "Enter a valid phone number, like +237 6XX XX XX XX."
        else:
            existing_phone = db.execute(
                select(UserContact.user_id).where(
                    UserContact.phone_lookup == lookup_hash(phone_e164, "phone"),
                    UserContact.user_id != user.id,
                )
            ).scalar_one_or_none()
            if existing_phone is not None:
                fields["phone"] = "This phone number is already used by another account."

    wa_e164: str | None = None
    if body.whatsapp is not None and body.whatsapp.strip():
        wa_e164 = normalise_phone(body.whatsapp.strip(), new_country)
        if wa_e164 is None:
            fields["whatsapp"] = "Enter a valid WhatsApp number, like +237 6XX XX XX XX."

    if fields:
        raise ApiError(422, "Some fields need attention.", fields=fields)

    changed: list[str] = []
    if body.display_name is not None and body.display_name.strip() != user.display_name:
        user.display_name = body.display_name.strip()
        changed.append("display_name")
    if body.username is not None and body.username != user.username:
        user.username = body.username
        changed.append("username")
    if body.email is not None and new_email != user.email.lower():
        user.email = new_email
        changed.append("email")
    if body.country is not None and body.country != user.country:
        user.country = body.country
        changed.append("country")
    if body.password is not None:
        user.password_hash = hash_password(body.password)
        revoke_all(db, user.id)
        changed.append("password")

    if phone_e164 is not None or wa_e164 is not None:
        contact = db.get(UserContact, user.id)
        if contact is None:
            contact = UserContact(user_id=user.id)
            db.add(contact)
        if phone_e164 is not None:
            contact.phone_ciphertext = encrypt(phone_e164)
            contact.phone_lookup = lookup_hash(phone_e164, "phone")
            changed.append("phone")
        if wa_e164 is not None:
            contact.whatsapp_ciphertext = encrypt(wa_e164)
            changed.append("whatsapp")
        contact.updated_at = now()

    changed_summary = ",".join(changed) if changed else "no_change"
    if len(changed_summary) > 40:
        changed_summary = f"{len(changed)}_fields_updated"

    db.add(
        StatusEvent(
            subject_user_id=user.id,
            event_type="member.credentials_updated",
            old_status=None,
            new_status=changed_summary,
            actor_user_id=current.user.id,
            reason=body.reason,
        )
    )
    audit.record(
        db,
        actor=current.user.id,
        action="member.credentials_updated",
        target_type="user",
        target_id=user.id,
        reason=body.reason,
        metadata={"fields": changed},
    )
    db.commit()
    return _member_detail(db, user)


@router.post(
    "/members/{member_id}/status",
    response_model=a.AdminMemberDetail,
    operation_id="adminSetMemberStatus",
)
def set_member_status(
    member_id: uuid.UUID, body: a.MemberStatusChange, current: Admin, db: Db
) -> a.AdminMemberDetail:
    user = _user_or_404(db, member_id)
    _require_outranks(current.user, user)
    if user.account_status in ("closed", "pending_verification"):
        raise ApiError(409, "Only active or suspended accounts can be changed here.")
    old = user.account_status
    if old == body.status:
        return _member_detail(db, user)
    user.account_status = body.status
    if body.status == "suspended":
        revoke_all(db, user.id)
    elif body.status == "active":
        user.system_owned_at = None
    db.add(
        StatusEvent(
            subject_user_id=user.id,
            event_type="account.status",
            old_status=old,
            new_status=body.status,
            actor_user_id=current.user.id,
            reason=body.reason,
        )
    )
    notify(db, user.id, "account.status", status=body.status, reason=body.reason)
    audit.record(
        db,
        actor=current.user.id,
        action=f"member.{'suspend' if body.status == 'suspended' else 'reactivate'}",
        target_type="user",
        target_id=user.id,
        reason=body.reason,
    )
    db.commit()
    return _member_detail(db, user)


@router.post(
    "/members/{member_id}/level",
    response_model=a.AdminMemberDetail,
    operation_id="adminSetMemberLevel",
)
def set_member_level(
    member_id: uuid.UUID, body: a.MemberLevelChange, current: Admin, db: Db
) -> a.AdminMemberDetail:
    """Levels change only by an administrator, with a reason (PRD §9). Nothing changes them automatically."""
    user = _user_or_404(db, member_id)
    _require_outranks(current.user, user)
    level = db.execute(
        select(CommunityLevel).where(CommunityLevel.code == body.level_code, CommunityLevel.active)
    ).scalar_one_or_none()
    if level is None:
        raise ApiError(
            422, "Unknown level.", fields={"level_code": "Choose one of the five levels."}
        )
    old = level_ref(db, user.current_level_id)
    user.current_level_id = level.id
    db.add(
        StatusEvent(
            subject_user_id=user.id,
            event_type="level.updated",
            old_status=old.code if old else None,
            new_status=level.code,
            actor_user_id=current.user.id,
            reason=body.reason,
        )
    )
    notify(db, user.id, "level.updated", level=level.display_name)
    audit.record(
        db,
        actor=current.user.id,
        action="member.level",
        target_type="user",
        target_id=user.id,
        reason=body.reason,
        metadata={"from": old.code if old else None, "to": level.code},
    )
    db.commit()
    return _member_detail(db, user)


@router.post(
    "/members/{member_id}/role",
    response_model=a.AdminMemberDetail,
    operation_id="adminSetMemberRole",
)
def set_member_role(
    member_id: uuid.UUID, body: a.MemberRoleChange, current: SuperAdmin, db: Db
) -> a.AdminMemberDetail:
    user = _user_or_404(db, member_id)
    if user.id == current.user.id:
        raise ApiError(403, "You can't change your own access.")
    if user.role == "super_administrator" and body.role != "super_administrator":
        others = db.execute(
            select(func.count())
            .select_from(User)
            .where(
                User.role == "super_administrator",
                User.id != user.id,
                User.account_status == "active",
            )
        ).scalar_one()
        if others == 0:
            raise ApiError(409, "There must always be at least one super administrator.")
    old = user.role
    user.role = body.role
    revoke_all(db, user.id)  # new access applies from their next sign-in
    db.add(
        StatusEvent(
            subject_user_id=user.id,
            event_type="access.role",
            old_status=old,
            new_status=body.role,
            actor_user_id=current.user.id,
            reason=body.reason,
        )
    )
    audit.record(
        db,
        actor=current.user.id,
        action="member.role",
        target_type="user",
        target_id=user.id,
        reason=body.reason,
        metadata={"from": old, "to": body.role},
    )
    db.commit()
    return _member_detail(db, user)


@router.post(
    "/members/{member_id}/release-device",
    response_model=a.AdminMemberDetail,
    operation_id="adminReleaseDevice",
)
def release_device(
    member_id: uuid.UUID, body: a.RevokeRequest, current: Admin, db: Db
) -> a.AdminMemberDetail:
    """Appeal path for the one-account-per-device rule: lets the browsers this member signed up on
    create one more account (for example a family member sharing a phone)."""
    user = _user_or_404(db, member_id)
    _require_outranks(current.user, user)
    released = len(
        db.execute(
            update(SignupDevice)
            .where(SignupDevice.user_id == user.id, SignupDevice.released_at.is_(None))
            .values(released_at=now(), released_by=current.user.id)
            .returning(SignupDevice.device_hash)
        ).all()
    )
    if not released:
        raise ApiError(409, "This member has no device marker to release.")
    audit.record(
        db,
        actor=current.user.id,
        action="member.release_device",
        target_type="user",
        target_id=user.id,
        reason=body.reason,
    )
    db.commit()
    return _member_detail(db, user)


@router.post(
    "/members/{member_id}/confirm-account",
    response_model=a.AdminMemberDetail,
    operation_id="adminConfirmAccount",
)
def confirm_member_account(
    member_id: uuid.UUID, body: a.RevokeRequest, current: Admin, db: Db
) -> a.AdminMemberDetail:
    """Confirms a sign-up that never used its email link (for example, the email didn't arrive).
    Phone and one-account-per-device rules still apply; the reason goes to the audit log."""
    user = _user_or_404(db, member_id)
    _require_outranks(current.user, user)
    if user.email_verified_at is not None:
        raise ApiError(409, "This account is already confirmed.")
    confirm_account(
        db, user, actor=current.user.id, action="member.confirm_account", reason=body.reason
    )
    notify(db, user.id, "account.status", status="active", reason="The RISE 20 team confirmed it.")
    db.commit()
    return _member_detail(db, user)


# ---------------------------------------------------------------- groups and seats


def _group_row(db: Session, g: CommunityGroup) -> a.AdminGroupRow:
    filled = db.execute(
        select(func.count())
        .select_from(GroupPosition)
        .where(GroupPosition.group_id == g.id, GroupPosition.user_id.is_not(None))
    ).scalar_one()
    ref = group_ref(db, g)
    return a.AdminGroupRow.model_validate(
        {
            "id": g.id,
            "name": g.name,
            "level": ref.level,
            "status": g.status,
            "seats_filled": filled,
            "created_at": g.created_at,
        }
    )


def _group_detail(db: Session, g: CommunityGroup) -> a.AdminGroupDetail:
    reviewers = users_by_id(
        db,
        set(
            db.execute(
                select(GroupReviewer.user_id).where(GroupReviewer.group_id == g.id)
            ).scalars()
        ),
    )
    return a.AdminGroupDetail(
        **_group_row(db, g).model_dump(), reviewers=[member_ref(u) for u in reviewers.values()]
    )


def _group_or_404(db: Session, group_id: uuid.UUID) -> CommunityGroup:
    g = db.get(CommunityGroup, group_id)
    if g is None:
        raise ApiError(404, "That board wasn't found.")
    return g


@router.get("/groups", response_model=a.AdminGroupList, operation_id="adminListGroups")
def list_groups(current: Admin, db: Db) -> a.AdminGroupList:
    rows = db.execute(
        select(CommunityGroup).order_by(CommunityGroup.created_at.desc()).limit(500)
    ).scalars()
    return a.AdminGroupList(items=[_group_row(db, g) for g in rows])


@router.post(
    "/groups", status_code=201, response_model=a.AdminGroupDetail, operation_id="adminCreateGroup"
)
def create_board(body: a.GroupCreate, current: Admin, db: Db) -> a.AdminGroupDetail:
    g = create_group(
        db, name=body.name, level_code=body.level_code, actor=current.user.id, reason=body.reason
    )
    db.commit()
    return _group_detail(db, g)


@router.get("/groups/{group_id}", response_model=a.AdminGroupDetail, operation_id="adminGetGroup")
def get_group(group_id: uuid.UUID, current: Admin, db: Db) -> a.AdminGroupDetail:
    return _group_detail(db, _group_or_404(db, group_id))


@router.patch(
    "/groups/{group_id}", response_model=a.AdminGroupDetail, operation_id="adminUpdateGroup"
)
def update_group(
    group_id: uuid.UUID, body: a.GroupUpdate, current: Admin, db: Db
) -> a.AdminGroupDetail:
    g = _group_or_404(db, group_id)
    changes: dict[str, str] = {}
    if body.name and body.name != g.name:
        changes["name"] = body.name
        g.name = body.name
    if body.status and body.status != g.status:
        changes["status"] = body.status
        g.status = body.status
    if changes:
        audit.record(
            db,
            actor=current.user.id,
            action="group.update",
            target_type="group",
            target_id=g.id,
            reason=body.reason,
            metadata=changes,
        )
        if g.status == "active":
            db.flush()
            lv = db.get(CommunityLevel, g.level_id)
            if lv is not None and lv.code != "GENESIS":
                ensure_board_system_legend(db, g)
            maybe_auto_split(db, g.id, actor=current.user.id)
        db.commit()
    return _group_detail(db, g)


@router.post(
    "/groups/{group_id}/legend",
    response_model=a.AdminGroupDetail,
    operation_id="adminSeatLegend",
)
def seat_legend(
    group_id: uuid.UUID, body: a.GroupLegendAssign, current: Admin, db: Db
) -> a.AdminGroupDetail:
    """Seat an active member directly as confirmed Legend (Seat 1) on this board."""
    seat_board_legend(
        db,
        group_id=group_id,
        member_id=body.member_id,
        displace_existing_legend=body.displace_existing_legend,
        actor=current.user.id,
        reason=body.reason,
    )
    db.commit()
    return _group_detail(db, _group_or_404(db, group_id))


@router.post(
    "/groups/{group_id}/reviewers",
    response_model=a.AdminGroupDetail,
    operation_id="adminGrantReviewer",
)
def grant_reviewer(
    group_id: uuid.UUID, body: a.ReviewerGrant, current: Admin, db: Db
) -> a.AdminGroupDetail:
    g = _group_or_404(db, group_id)
    member = _user_or_404(db, body.member_id)
    if member.account_status != "active":
        raise ApiError(
            422, "Only active members can review.", fields={"member_id": "Choose an active member."}
        )
    if db.get(GroupReviewer, (g.id, member.id)) is None:
        db.add(GroupReviewer(group_id=g.id, user_id=member.id, granted_by=current.user.id))
        audit.record(
            db,
            actor=current.user.id,
            action="group.grant_reviewer",
            target_type="group",
            target_id=g.id,
            reason=body.reason,
            metadata={"member": str(member.id)},
        )
        db.commit()
    return _group_detail(db, g)


@router.delete(
    "/groups/{group_id}/reviewers/{member_id}",
    response_model=a.AdminGroupDetail,
    operation_id="adminRevokeReviewer",
)
def revoke_reviewer(
    group_id: uuid.UUID, member_id: uuid.UUID, current: Admin, db: Db
) -> a.AdminGroupDetail:
    g = _group_or_404(db, group_id)
    row = db.get(GroupReviewer, (g.id, member_id))
    if row is None:
        raise ApiError(404, "That member isn't a reviewer for this board.")
    db.delete(row)
    audit.record(
        db,
        actor=current.user.id,
        action="group.revoke_reviewer",
        target_type="group",
        target_id=g.id,
        metadata={"member": str(member_id)},
    )
    db.commit()
    return _group_detail(db, g)


def _proposal_out(db: Session, p: AssignmentProposal) -> a.ProposalOut:
    users = users_by_id(db, {x for x in (p.user_id, p.proposed_by, p.reviewed_by) if x})
    group = db.get(CommunityGroup, p.group_id)
    assert group is not None
    return a.ProposalOut(
        id=p.id,
        group=group_ref(db, group),
        seat_index=p.seat_index,
        action=p.action,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
        member=_ref(users, p.user_id),
        reason=p.reason,
        status=p.status,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
        proposed_by=member_ref(users[p.proposed_by]),
        proposed_at=p.proposed_at,
        reviewed_by=_ref(users, p.reviewed_by),
        reviewed_at=p.reviewed_at,
        review_note=p.review_note,
    )


@router.get(
    "/assignment-proposals", response_model=a.ProposalPage, operation_id="adminListProposals"
)
def list_proposals(
    current: Admin, db: Db, q: Annotated[a.ProposalQuery, Query()]
) -> a.ProposalPage:
    stmt = select(AssignmentProposal)
    if q.status:
        stmt = stmt.where(AssignmentProposal.status == q.status)
    if q.group_id:
        stmt = stmt.where(AssignmentProposal.group_id == q.group_id)
    stmt = _page_filter(stmt, AssignmentProposal.proposed_at, AssignmentProposal.id, q.cursor)
    rows = list(
        db.execute(
            stmt.order_by(
                AssignmentProposal.proposed_at.desc(), AssignmentProposal.id.desc()
            ).limit(q.limit + 1)
        ).scalars()
    )
    more = len(rows) > q.limit
    rows = rows[: q.limit]
    return a.ProposalPage(
        items=[_proposal_out(db, p) for p in rows],
        next_cursor=encode_cursor(rows[-1].proposed_at, rows[-1].id) if more and rows else None,
    )


@router.post(
    "/assignment-proposals",
    status_code=201,
    response_model=a.ProposalOut,
    operation_id="adminCreateProposal",
)
def create_proposal(body: a.ProposalCreate, current: Admin, db: Db) -> a.ProposalOut:
    """Seat changes are proposed by one administrator and applied only when another approves (PRD §10, §16)."""
    g = _group_or_404(db, body.group_id)
    if g.status != "active":
        raise ApiError(409, "Seats can only change on an active board.")
    position = db.execute(
        select(GroupPosition).where(
            GroupPosition.group_id == g.id, GroupPosition.seat_index == body.seat_index
        )
    ).scalar_one()
    if body.action == "assign":
        if body.member_id is None:
            raise ApiError(
                422,
                "Choose the member to seat.",
                fields={"member_id": "Choose the member to seat."},
            )
        if position.user_id is not None:
            raise ApiError(409, "That seat is taken. Propose vacating it first.")
        member = _user_or_404(db, body.member_id)
        if member.account_status != "active":
            raise ApiError(
                422,
                "Only active members can be seated.",
                fields={"member_id": "Choose an active member."},
            )
        if seat_of(db, member.id, g.id) is not None:
            raise ApiError(
                409, "That member already has a seat on this board. Propose vacating it first."
            )
    elif position.user_id is None:
        raise ApiError(409, "That seat is already open.")
    clash = db.execute(
        select(AssignmentProposal.id).where(
            AssignmentProposal.group_id == g.id,
            AssignmentProposal.seat_index == body.seat_index,
            AssignmentProposal.status == "pending",
        )
    ).first()
    if clash:
        raise ApiError(409, "There is already a pending proposal for that seat.")
    p = AssignmentProposal(
        group_id=g.id,
        seat_index=body.seat_index,
        action=body.action,
        user_id=body.member_id if body.action == "assign" else None,
        reason=body.reason,
        proposed_by=current.user.id,
    )
    db.add(p)
    db.flush()
    audit.record(
        db,
        actor=current.user.id,
        action="proposal.create",
        target_type="group",
        target_id=g.id,
        reason=body.reason,
        metadata={"seat": body.seat_index, "action": body.action, "proposal": str(p.id)},
    )
    db.commit()
    db.refresh(p)
    return _proposal_out(db, p)


@router.post(
    "/assignment-proposals/{proposal_id}/decision",
    response_model=a.ProposalOut,
    operation_id="adminDecideProposal",
)
def decide_proposal(
    proposal_id: uuid.UUID, body: a.ProposalDecision, current: Admin, db: Db
) -> a.ProposalOut:
    p = db.execute(
        select(AssignmentProposal).where(AssignmentProposal.id == proposal_id).with_for_update()
    ).scalar_one_or_none()
    if p is None:
        raise ApiError(404, "That proposal wasn't found.")
    if p.status != "pending":
        raise ApiError(409, "That proposal has already been decided.")
    if p.proposed_by == current.user.id:
        raise ApiError(403, "A different administrator must approve or reject your proposal.")
    # Status and reviewer change together (a database rule requires it).
    p.status = "rejected" if body.decision == "reject" else "applied"
    p.reviewed_by = current.user.id
    p.reviewed_at = now()
    p.review_note = body.note
    if body.decision == "reject":
        audit.record(
            db,
            actor=current.user.id,
            action="proposal.reject",
            target_type="group",
            target_id=p.group_id,
            reason=body.note,
            metadata={"proposal": str(p.id)},
        )
    else:
        apply_assignment(
            db,
            group_id=p.group_id,
            seat_index=p.seat_index,
            user_id=p.user_id,
            actor=p.proposed_by,
            approver=current.user.id,
            reason=p.reason,
        )
        if p.user_id is not None:
            db.flush()
            maybe_auto_split(db, p.group_id, actor=current.user.id)
    db.commit()
    return _proposal_out(db, p)


@router.post(
    "/assignment-proposals/{proposal_id}/cancel",
    response_model=a.ProposalOut,
    operation_id="adminCancelProposal",
)
def cancel_proposal(proposal_id: uuid.UUID, current: Admin, db: Db) -> a.ProposalOut:
    p = db.get(AssignmentProposal, proposal_id)
    if p is None:
        raise ApiError(404, "That proposal wasn't found.")
    if p.proposed_by != current.user.id:
        raise ApiError(403, "Only the administrator who proposed it can withdraw it.")
    if p.status != "pending":
        raise ApiError(409, "That proposal has already been decided.")
    p.status = "cancelled"
    audit.record(
        db,
        actor=current.user.id,
        action="proposal.cancel",
        target_type="group",
        target_id=p.group_id,
        metadata={"proposal": str(p.id)},
    )
    db.commit()
    return _proposal_out(db, p)


@router.get(
    "/reorganisation-demo",
    response_model=a.ReorganisationDemo,
    operation_id="adminReorganisationDemo",
)
def reorganisation_demo(current: Admin) -> a.ReorganisationDemo:
    """PRD §10 illustration on fictional data. Nothing is read or saved."""

    def demo(index: int, label: str) -> a.DemoSeat:
        s = seat(index)
        return a.DemoSeat(index=index, role=s.role, branch=s.branch, label=label)

    original = [demo(i, f"Demo member {i}") for i in range(1, 16)]

    def branch_board(
        guide: int, builders: tuple[int, int], sparks: tuple[int, int, int, int]
    ) -> list[a.DemoSeat]:
        mapping = {
            1: guide,
            2: builders[0],
            3: builders[1],
            4: sparks[0],
            5: sparks[1],
            6: sparks[2],
            7: sparks[3],
        }
        return [
            demo(i, f"Demo member {mapping[i]}" if i in mapping else "Open position")
            for i in range(1, 16)
        ]

    return a.ReorganisationDemo(
        original=original,
        left_board=branch_board(2, (4, 5), (8, 9, 10, 11)),
        right_board=branch_board(3, (6, 7), (12, 13, 14, 15)),
        note=(
            "Illustration only, on fictional data. Real boards change only through seat proposals "
            "approved by a second administrator. Nothing here moves anyone automatically."
        ),
    )


# ---------------------------------------------------------------- moderation


def _report_row(db: Session, r: Report) -> a.AdminReportRow:
    users = users_by_id(db, {x for x in (r.reporter_user_id, r.target_user_id, r.handled_by) if x})
    excerpt = None
    if r.target_message_id:
        m = db.get(ChatMessage, r.target_message_id)
        excerpt = m.body[:200] if m else None
    return a.AdminReportRow(
        id=r.id,
        reporter=member_ref(users[r.reporter_user_id]),
        target_type=r.target_type,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
        target_member=_ref(users, r.target_user_id),
        target_message_id=r.target_message_id,
        target_message_excerpt=excerpt,
        category=r.category,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
        details=r.details,
        status=r.status,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
        created_at=r.created_at,
        handled_by=_ref(users, r.handled_by),
        handled_at=r.handled_at,
        outcome_note=r.outcome_note,
    )


@router.get("/reports", response_model=a.AdminReportPage, operation_id="adminListReports")
def list_reports(
    current: Staff, db: Db, q: Annotated[a.AdminReportQuery, Query()]
) -> a.AdminReportPage:
    stmt = select(Report)
    if q.status:
        stmt = stmt.where(Report.status == q.status)
    stmt = _page_filter(stmt, Report.created_at, Report.id, q.cursor)
    rows = list(
        db.execute(
            stmt.order_by(Report.created_at.desc(), Report.id.desc()).limit(q.limit + 1)
        ).scalars()
    )
    more = len(rows) > q.limit
    rows = rows[: q.limit]
    return a.AdminReportPage(
        items=[_report_row(db, r) for r in rows],
        next_cursor=encode_cursor(rows[-1].created_at, rows[-1].id) if more and rows else None,
    )


@router.post(
    "/reports/{report_id}/resolve",
    response_model=a.AdminReportRow,
    operation_id="adminResolveReport",
)
def resolve_report(
    report_id: uuid.UUID, body: a.ReportResolution, current: Staff, db: Db
) -> a.AdminReportRow:
    r = db.get(Report, report_id)
    if r is None:
        raise ApiError(404, "That report wasn't found.")
    if r.status != "open":
        raise ApiError(409, "That report is already closed.")
    r.status = body.outcome
    r.handled_by = current.user.id
    r.handled_at = now()
    r.outcome_note = body.note
    notify(
        db,
        r.reporter_user_id,
        "report.outcome",
        outcome="action taken" if body.outcome == "actioned" else "no action needed",
    )
    audit.record(
        db,
        actor=current.user.id,
        action=f"report.{body.outcome}",
        target_type="report",
        target_id=r.id,
        reason=body.note,
    )
    db.commit()
    return _report_row(db, r)


ACTION_TEXT: Final = {
    "warn": "You received a warning",
    "restrict_chat": "Your chat access was paused",
    "suspend": "Your account was suspended",
    "reactivate": "Your access was restored",
    "hide_message": "One of your messages was hidden",
    "restore_message": "One of your messages was restored",
}


@router.post(
    "/moderation-actions",
    status_code=201,
    response_model=a.ModerationActionOut,
    operation_id="adminCreateModerationAction",
)
def moderate(body: a.ModerationActionCreate, current: Staff, db: Db) -> a.ModerationActionOut:
    target_id = body.target_member_id
    message = db.get(ChatMessage, body.target_message_id) if body.target_message_id else None
    if body.action in ("hide_message", "restore_message"):
        if message is None:
            raise ApiError(
                422, "Choose the message.", fields={"target_message_id": "Choose the message."}
            )
        message.moderation_status = "hidden" if body.action == "hide_message" else "visible"
        target_id = message.sender_user_id
    if target_id is None:
        raise ApiError(422, "Choose the member.", fields={"target_member_id": "Choose the member."})
    target = _user_or_404(db, target_id)
    _require_outranks(current.user, target)
    if body.action in ("suspend", "reactivate"):
        if current.user.role not in ("administrator", "super_administrator"):
            raise ApiError(403, "Suspending and reactivating accounts needs an administrator.")
        if target.account_status in ("closed", "pending_verification"):
            raise ApiError(409, "Only active or suspended accounts can be changed.")
        target.account_status = "suspended" if body.action == "suspend" else "active"
        if body.action == "suspend":
            revoke_all(db, target.id)
    action = ModerationAction(
        moderator_user_id=current.user.id,
        target_user_id=target.id,
        target_message_id=message.id if message else None,
        report_id=body.report_id,
        action=body.action,
        reason=body.reason,
        expires_at=body.expires_at,
    )
    db.add(action)
    db.add(
        StatusEvent(
            subject_user_id=target.id,
            event_type=f"moderation.{body.action}",
            old_status=None,
            new_status=None,
            actor_user_id=current.user.id,
            reason=body.reason,
        )
    )
    notify(db, target.id, "moderation.outcome", action=ACTION_TEXT[body.action], reason=body.reason)
    db.flush()
    audit.record(
        db,
        actor=current.user.id,
        action=f"moderation.{body.action}",
        target_type="user",
        target_id=target.id,
        reason=body.reason,
        metadata={"message": str(message.id)} if message else None,
    )
    db.commit()
    db.refresh(action)
    return a.ModerationActionOut(
        id=action.id,
        action=action.action,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
        target_member=member_ref(target),
        target_message_id=action.target_message_id,
        reason=action.reason,
        moderator=member_ref(current.user),
        created_at=action.created_at,
        expires_at=action.expires_at,
    )


# ---------------------------------------------------------------- announcements


def _announcement_row(db: Session, x: Announcement) -> a.AdminAnnouncementRow:
    author = db.get(User, x.created_by)
    assert author is not None
    return a.AdminAnnouncementRow(
        id=x.id,
        title=x.title,
        send_email=x.send_email,
        created_by=member_ref(author),
        created_at=x.created_at,
        published_at=x.published_at,
    )


@router.get(
    "/announcements", response_model=a.AdminAnnouncementList, operation_id="adminListAnnouncements"
)
def list_announcements(current: Admin, db: Db) -> a.AdminAnnouncementList:
    rows = db.execute(
        select(Announcement).order_by(Announcement.created_at.desc()).limit(200)
    ).scalars()
    return a.AdminAnnouncementList(items=[_announcement_row(db, x) for x in rows])


@router.post(
    "/announcements",
    status_code=201,
    response_model=a.AdminAnnouncementRow,
    operation_id="adminCreateAnnouncement",
)
def create_announcement(
    body: a.AnnouncementCreate, current: Admin, db: Db
) -> a.AdminAnnouncementRow:
    x = Announcement(
        title=body.title,
        body=body.body,
        send_email=body.send_email,
        created_by=current.user.id,
        published_at=now() if body.publish else None,
    )
    db.add(x)
    db.flush()
    if body.publish:
        excerpt = body.body if len(body.body) <= 280 else body.body[:277] + "…"
        for member_id in db.execute(
            select(User.id).where(User.account_status == "active")
        ).scalars():
            notify(
                db,
                member_id,
                "announcement",
                email=body.send_email,
                announcement_id=x.id,
                title=body.title,
                excerpt=excerpt,
            )
    audit.record(
        db,
        actor=current.user.id,
        action="announcement.create",
        target_type="announcement",
        target_id=x.id,
        metadata={"published": body.publish, "email": body.send_email},
    )
    db.commit()
    return _announcement_row(db, x)


@router.get(
    "/announcements/{announcement_id}/deliveries",
    response_model=a.DeliveryCounts,
    operation_id="adminAnnouncementDeliveries",
)
def announcement_deliveries(announcement_id: uuid.UUID, current: Admin, db: Db) -> a.DeliveryCounts:
    if db.get(Announcement, announcement_id) is None:
        raise ApiError(404, "That announcement wasn't found.")
    rows = db.execute(
        select(EmailDelivery.status, func.count())
        .where(EmailDelivery.announcement_id == announcement_id)
        .group_by(EmailDelivery.status)
    ).all()
    counts = {"queued": 0, "sent": 0, "failed": 0} | {str(status): int(n) for status, n in rows}
    return a.DeliveryCounts(announcement_id=announcement_id, counts=counts)  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]


# ---------------------------------------------------------------- invitations


@router.get(
    "/invitations/summary",
    response_model=a.InvitationMonitoring,
    operation_id="adminInvitationSummary",
)
def invitation_summary(current: Admin, db: Db) -> a.InvitationMonitoring:
    since = now() - timedelta(days=7)

    def count(*where: Any) -> int:
        return int(
            db.execute(select(func.count()).select_from(Invitation).where(*where)).scalar_one()
        )

    limited = db.execute(
        select(func.count())
        .select_from(RateLimit)
        .where(
            RateLimit.key.like("invite:%"), RateLimit.hits > 20, RateLimit.window_started_at > since
        )
    ).scalar_one()
    return a.InvitationMonitoring(
        created_last_7_days=count(Invitation.created_at > since),
        used_last_7_days=count(Invitation.used_at > since),
        expired_last_7_days=count(
            Invitation.expires_at > since,
            Invitation.expires_at <= now(),
            Invitation.used_at.is_(None),
            Invitation.revoked_at.is_(None),
        ),
        revoked_last_7_days=count(Invitation.revoked_at > since),
        rate_limited_last_7_days=int(limited),
    )


def _invitation_row(db: Session, inv: Invitation) -> a.AdminInvitationRow:
    inviter = db.get(User, inv.inviter_user_id)
    assert inviter is not None
    return a.AdminInvitationRow(
        id=inv.id,
        inviter=member_ref(inviter),
        status=invitation_status(inv),
        created_at=inv.created_at,
        expires_at=inv.expires_at,
    )


@router.get(
    "/invitations", response_model=a.AdminInvitationPage, operation_id="adminListInvitations"
)
def list_all_invitations(
    current: Admin, db: Db, q: Annotated[CursorQuery, Query()]
) -> a.AdminInvitationPage:
    stmt = _page_filter(select(Invitation), Invitation.created_at, Invitation.id, q.cursor)
    rows = list(
        db.execute(
            stmt.order_by(Invitation.created_at.desc(), Invitation.id.desc()).limit(q.limit + 1)
        ).scalars()
    )
    more = len(rows) > q.limit
    rows = rows[: q.limit]
    return a.AdminInvitationPage(
        items=[_invitation_row(db, i) for i in rows],
        next_cursor=encode_cursor(rows[-1].created_at, rows[-1].id) if more and rows else None,
    )


@router.post(
    "/invitations/{invitation_id}/revoke",
    response_model=a.AdminInvitationRow,
    operation_id="adminRevokeInvitation",
)
def admin_revoke_invitation(
    invitation_id: uuid.UUID, body: a.RevokeRequest, current: Admin, db: Db
) -> a.AdminInvitationRow:
    inv = db.get(Invitation, invitation_id)
    if inv is None:
        raise ApiError(404, "That link wasn't found.")
    if invitation_status(inv) != "active":
        raise ApiError(409, "That link is no longer active.")
    inv.revoked_at = now()
    audit.record(
        db,
        actor=current.user.id,
        action="invitation.admin_revoke",
        target_type="invitation",
        target_id=inv.id,
        reason=body.reason,
    )
    db.commit()
    return _invitation_row(db, inv)


# ---------------------------------------------------------------- audit


@router.get("/audit-logs", response_model=a.AuditPage, operation_id="adminListAuditLogs")
def list_audit(current: Admin, db: Db, q: Annotated[a.AuditQuery, Query()]) -> a.AuditPage:
    stmt = select(AuditLog)
    if q.action:
        stmt = stmt.where(AuditLog.action.startswith(q.action))
    if q.actor_id:
        stmt = stmt.where(AuditLog.actor_user_id == q.actor_id)
    if q.target_type:
        stmt = stmt.where(AuditLog.target_type == q.target_type)
    if q.target_id:
        stmt = stmt.where(AuditLog.target_id == q.target_id)
    if q.since:
        stmt = stmt.where(AuditLog.created_at >= q.since)
    if q.until:
        stmt = stmt.where(AuditLog.created_at <= q.until)
    if q.cursor:
        try:
            stmt = stmt.where(AuditLog.seq < int(q.cursor))
        except ValueError as exc:
            raise ApiError(
                422, "That page link isn't valid.", fields={"cursor": "Invalid cursor"}
            ) from exc
    rows = list(db.execute(stmt.order_by(AuditLog.seq.desc()).limit(q.limit + 1)).scalars())
    more = len(rows) > q.limit
    rows = rows[: q.limit]
    users = users_by_id(db, {x for r in rows for x in (r.actor_user_id, r.approver_user_id) if x})
    return a.AuditPage(
        items=[
            a.AuditEntry(
                seq=r.seq,
                actor=_ref(users, r.actor_user_id),
                approver=_ref(users, r.approver_user_id),
                action=r.action,
                target_type=r.target_type,
                target_id=r.target_id,
                reason=r.reason,
                metadata=r.metadata_,
                created_at=r.created_at,
            )
            for r in rows
        ],
        next_cursor=str(rows[-1].seq) if more and rows else None,
    )


@router.get(
    "/audit-logs/verify", response_model=a.AuditVerification, operation_id="adminVerifyAuditLog"
)
def verify_audit(current: Admin, db: Db) -> a.AuditVerification:
    broken = db.execute(text("SELECT verify_audit_chain()")).scalar_one()
    rows = db.execute(select(func.count()).select_from(AuditLog)).scalar_one()
    return a.AuditVerification(
        intact=broken is None, first_broken_seq=broken, rows_checked=rows, checked_at=now()
    )


# ---------------------------------------------------------------- configuration

# Settings administrators may change, with the type each must have.
EDITABLE: Final[dict[str, type]] = {
    "labels.roles": dict,
    "labels.levels": dict,
    "labels.seat_statuses": dict,
    "invitations.expiry_hours": int,
    "registration.invitation_only": bool,
    "registration.one_account_per_device": bool,
    "timers.gift_payment_hours": int,
    "timers.advancement_hours": int,
}


def _label_map(value: object) -> dict[str, str] | None:
    """The value as a map of short text labels, or None if it isn't one."""
    if not isinstance(value, dict):
        return None
    out: dict[str, str] = {}
    for k, v in cast("dict[object, object]", value).items():
        if not isinstance(k, str) or not isinstance(v, str) or not 0 < len(v) <= 40:
            return None
        out[k] = v
    return out


def _config_entry(db: Session, row: AppConfig) -> a.ConfigEntry:
    by = db.get(User, row.updated_by) if row.updated_by else None
    return a.ConfigEntry(
        key=row.key,
        value=row.value,
        updated_at=row.updated_at,
        updated_by=member_ref(by) if by else None,
    )


@router.get("/config", response_model=a.ConfigList, operation_id="adminListConfig")
def list_config(current: Admin, db: Db) -> a.ConfigList:
    rows = db.execute(select(AppConfig).order_by(AppConfig.key)).scalars()
    return a.ConfigList(items=[_config_entry(db, r) for r in rows])


@router.put("/config/{key}", response_model=a.ConfigEntry, operation_id="adminUpdateConfig")
def update_config(key: str, body: a.ConfigUpdate, current: Admin, db: Db) -> a.ConfigEntry:
    expected = EDITABLE.get(key)
    if expected is None:
        raise ApiError(404, "That setting can't be changed here.")
    value = body.value
    if expected is bool and not isinstance(value, bool):
        raise ApiError(422, "This setting is on or off.", fields={"value": "Use true or false."})
    if expected is int and (
        isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 72
    ):
        raise ApiError(
            422, "Enter a whole number of hours from 1 to 72.", fields={"value": "Enter 1 to 72."}
        )
    if expected is dict:
        labels = _label_map(value)
        if labels is None:
            raise ApiError(
                422,
                "Labels must be short text.",
                fields={"value": "Each label: 1 to 40 characters."},
            )
        current_row = db.get(AppConfig, key)
        before = _label_map(current_row.value) if current_row is not None else None
        if before is not None and set(labels) != set(before):
            raise ApiError(
                422,
                "Keep the same label names; only their text can change.",
                fields={"value": "Same keys as before."},
            )
    row = db.get(AppConfig, key) or AppConfig(key=key)
    old = row.value if row.key else None
    row.value = value
    row.updated_by = current.user.id
    row.updated_at = now()
    db.merge(row)
    audit.record(
        db,
        actor=current.user.id,
        action="config.update",
        target_type="config",
        target_id=key,
        reason=body.reason,
        metadata={"from": old, "to": value},
    )
    db.commit()
    saved = db.get(AppConfig, key)
    assert saved is not None
    return _config_entry(db, saved)


def _type_out(t: ReviewType) -> ReviewTypeOut:
    return ReviewTypeOut(code=t.code, name=t.name, description=t.description, active=t.active)


@router.get(
    "/review-types", response_model=a.AdminReviewTypeList, operation_id="adminListReviewTypes"
)
def list_review_types(current: Admin, db: Db) -> a.AdminReviewTypeList:
    return a.AdminReviewTypeList(
        items=[
            _type_out(t) for t in db.execute(select(ReviewType).order_by(ReviewType.id)).scalars()
        ]
    )


@router.post(
    "/review-types",
    status_code=201,
    response_model=ReviewTypeOut,
    operation_id="adminCreateReviewType",
)
def create_review_type(body: a.ReviewTypeCreate, current: Admin, db: Db) -> ReviewTypeOut:
    if db.execute(select(ReviewType.id).where(ReviewType.code == body.code)).first():
        raise ApiError(409, "A review type with that code already exists.")
    t = ReviewType(code=body.code, name=body.name, description=body.description)
    db.add(t)
    audit.record(
        db,
        actor=current.user.id,
        action="review_type.create",
        target_type="review_type",
        target_id=body.code,
        reason=body.reason,
    )
    db.commit()
    db.refresh(t)
    return _type_out(t)


@router.patch(
    "/review-types/{code}", response_model=ReviewTypeOut, operation_id="adminUpdateReviewType"
)
def update_review_type(
    code: str, body: a.ReviewTypeUpdate, current: Admin, db: Db
) -> ReviewTypeOut:
    t = db.execute(select(ReviewType).where(ReviewType.code == code)).scalar_one_or_none()
    if t is None:
        raise ApiError(404, "That review type wasn't found.")
    if body.name is not None:
        t.name = body.name
    if body.description is not None:
        t.description = body.description
    if body.active is not None:
        t.active = body.active
    audit.record(
        db,
        actor=current.user.id,
        action="review_type.update",
        target_type="review_type",
        target_id=code,
        reason=body.reason,
    )
    db.commit()
    return _type_out(t)


# ---------------------------------------------------------------- support and closures


def _support_row(db: Session, r: SupportRequest) -> a.AdminSupportRow:
    users = users_by_id(db, {x for x in (r.user_id, r.handled_by) if x})
    return a.AdminSupportRow(
        id=r.id,
        member=_ref(users, r.user_id),
        contact_email=r.contact_email,
        category=r.category,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
        subject=r.subject,
        body=r.body,
        status=r.status,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
        created_at=r.created_at,
        handled_by=_ref(users, r.handled_by),
        resolution_note=r.resolution_note,
    )


@router.get(
    "/support-requests", response_model=a.AdminSupportPage, operation_id="adminListSupportRequests"
)
def list_support(current: Staff, db: Db, q: Annotated[CursorQuery, Query()]) -> a.AdminSupportPage:
    stmt = _page_filter(
        select(SupportRequest), SupportRequest.created_at, SupportRequest.id, q.cursor
    )
    rows = list(
        db.execute(
            stmt.order_by(SupportRequest.created_at.desc(), SupportRequest.id.desc()).limit(
                q.limit + 1
            )
        ).scalars()
    )
    more = len(rows) > q.limit
    rows = rows[: q.limit]
    return a.AdminSupportPage(
        items=[_support_row(db, r) for r in rows],
        next_cursor=encode_cursor(rows[-1].created_at, rows[-1].id) if more and rows else None,
    )


@router.patch(
    "/support-requests/{request_id}",
    response_model=a.AdminSupportRow,
    operation_id="adminUpdateSupportRequest",
)
def update_support(
    request_id: uuid.UUID, body: a.SupportUpdate, current: Staff, db: Db
) -> a.AdminSupportRow:
    r = db.get(SupportRequest, request_id)
    if r is None:
        raise ApiError(404, "That request wasn't found.")
    r.status = body.status
    r.resolution_note = body.resolution_note
    r.handled_by = current.user.id
    r.handled_at = now()
    audit.record(
        db,
        actor=current.user.id,
        action="support.update",
        target_type="support_request",
        target_id=r.id,
        metadata={"status": body.status},
    )
    db.commit()
    return _support_row(db, r)


def _closure_row(db: Session, c: AccountClosureRequest) -> a.AdminClosureRow:
    users = users_by_id(db, {x for x in (c.user_id, c.processed_by) if x})
    return a.AdminClosureRow(
        id=c.id,
        member=member_ref(users[c.user_id]),
        reason=c.reason,
        status=c.status,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
        created_at=c.created_at,
        processed_by=_ref(users, c.processed_by),
        processed_at=c.processed_at,
        note=c.note,
    )


@router.get(
    "/closure-requests", response_model=a.AdminClosureList, operation_id="adminListClosureRequests"
)
def list_closures(current: Admin, db: Db) -> a.AdminClosureList:
    rows = db.execute(
        select(AccountClosureRequest).order_by(AccountClosureRequest.created_at.desc()).limit(200)
    ).scalars()
    return a.AdminClosureList(items=[_closure_row(db, c) for c in rows])


@router.post(
    "/closure-requests/{closure_id}/decision",
    response_model=a.AdminClosureRow,
    operation_id="adminDecideClosure",
)
def decide_closure(
    closure_id: uuid.UUID, body: a.ClosureDecision, current: Admin, db: Db
) -> a.AdminClosureRow:
    c = db.get(AccountClosureRequest, closure_id)
    if c is None:
        raise ApiError(404, "That request wasn't found.")
    if c.status != "pending":
        raise ApiError(409, "That request has already been handled.")
    c.processed_by = current.user.id
    c.processed_at = now()
    c.note = body.note
    if body.decision == "reject":
        c.status = "rejected"
        audit.record(
            db,
            actor=current.user.id,
            action="closure.reject",
            target_type="user",
            target_id=c.user_id,
            reason=body.note,
        )
        db.commit()
        return _closure_row(db, c)

    user = _user_or_404(db, c.user_id)
    for position in seats_of(db, user.id, active_only=False):
        apply_assignment(
            db,
            group_id=position.group_id,
            seat_index=position.seat_index,
            user_id=None,
            actor=current.user.id,
            approver=None,
            reason="Account closed",
        )
    revoke_all(db, user.id)
    contact = db.get(UserContact, user.id)
    if contact is not None:
        db.delete(contact)
    avatar = db.get(UserAvatar, user.id)
    if avatar is not None:
        db.delete(avatar)
    user.avatar_updated_at = None
    privacy = db.get(ProfilePrivacy, user.id)
    if privacy is not None:
        privacy.phone_visibility = privacy.whatsapp_visibility = privacy.email_visibility = (
            privacy.country_visibility
        ) = "private"
        privacy.directory_listed = False
    db.execute(
        update(GroupReviewer).where(GroupReviewer.user_id == user.id).values(user_id=user.id)
    )
    db.query(GroupReviewer).filter(GroupReviewer.user_id == user.id).delete()
    tag = uuid.uuid4().hex[:12]
    user.username = f"closed_{tag}"
    user.display_name = "Former member"
    user.email = f"closed-{tag}@closed.invalid"
    user.password_hash = "!"  # noqa: S105  # matches no password
    user.account_status = "closed"
    user.closed_at = now()
    c.status = "completed"
    audit.record(
        db,
        actor=current.user.id,
        action="closure.complete",
        target_type="user",
        target_id=user.id,
        reason=body.note,
    )
    db.commit()
    return _closure_row(db, c)
