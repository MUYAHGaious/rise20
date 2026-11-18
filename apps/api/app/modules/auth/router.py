"""Registration, email verification, sign-in, password recovery and sessions (PRD §11).

Every answer that could reveal whether an email is registered is identical
either way: same status, same message, and the same password-hashing work.
"""

import uuid
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError

from app import audit
from app.config import get_settings
from app.db.models import AuthToken, Invitation, ProfilePrivacy, User, UserContact, UserSession
from app.errors import ApiError
from app.mail import templates
from app.mail.sender import Mailer, get_mailer
from app.modules.profile.views import me_view
from app.schemas.auth import (
    ChangePasswordRequest,
    EmailOnlyRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    SessionItem,
    SessionList,
    SignedIn,
    VerifyEmailRequest,
)
from app.schemas.common import Message
from app.security import ratelimit
from app.security.crypto import encrypt
from app.security.passwords import hash_password, needs_rehash, password_problem, verify_password
from app.security.phones import normalise_phone
from app.security.sessions import Db, Member, clear_cookie, now, revoke_all, start_session
from app.security.tokens import hash_token, new_token

router = APIRouter(prefix="/auth", tags=["auth"])
MailerDep = Annotated[Mailer, Depends(get_mailer)]

REGISTERED = "Thanks. Check your email for a link to confirm your address."
RESET_SENT = "If an account uses that address, we've sent a link to choose a new password."
RESENT = "If that address needs confirming, we've sent a new link."


def _ip(request: Request) -> str:
    return ratelimit.client_ip(
        request.headers.get("x-forwarded-for"), request.client.host if request.client else None
    )


def _link(path: str, token: str) -> str:
    return f"{get_settings().public_origin}{path}?token={token}"


def _issue(db: Db, user: User, purpose: str, lifetime: timedelta) -> str:
    raw, token_hash = new_token()
    db.add(
        AuthToken(
            user_id=user.id, purpose=purpose, token_hash=token_hash, expires_at=now() + lifetime
        )
    )
    return raw


def _expire_tokens(db: Db, user_id: uuid.UUID, purpose: str) -> None:
    """Make every unused link of this kind stop working."""
    db.execute(
        update(AuthToken)
        .where(
            AuthToken.user_id == user_id, AuthToken.purpose == purpose, AuthToken.used_at.is_(None)
        )
        .values(used_at=now())
    )


def _by_email(db: Db, email: str) -> User | None:
    return db.execute(
        select(User).where(func.lower(User.email) == email.lower())
    ).scalar_one_or_none()


@router.post("/register", status_code=202, response_model=Message, operation_id="register")
def register(
    body: RegisterRequest, request: Request, db: Db, mailer: MailerDep, tasks: BackgroundTasks
) -> Message:
    s = get_settings()
    ratelimit.enforce(db, f"register:ip:{_ip(request)}", limit=10, window=timedelta(hours=1))

    fields: dict[str, str] = {}
    problem = password_problem(body.password, username=body.username, email=body.email)
    if problem:
        fields["password"] = problem
    phone = None
    if body.phone:
        phone = normalise_phone(body.phone, body.country)
        if phone is None:
            fields["phone"] = "Enter a valid phone number, like +237 6XX XX XX XX."
    username_taken = db.execute(
        select(User.id).where(func.lower(User.username) == body.username.lower())
    ).first()
    if username_taken:
        # Usernames are public, so saying one is taken reveals nothing private.
        fields["username"] = "That username is taken. Try another."
    if fields:
        raise ApiError(422, "Some fields need attention.", fields=fields)

    existing = _by_email(db, body.email)
    if existing is not None and existing.email_verified_at is not None:
        hash_password(body.password)  # same work as a real sign-up
        if ratelimit.hit(
            db, f"register:notice:{existing.email.lower()}", limit=2, window=timedelta(days=1)
        ):
            tasks.add_task(
                mailer.send,
                templates.already_registered(existing.email, f"{s.public_origin}/sign-in"),
            )
        db.commit()
        return Message(message=REGISTERED)
    if existing is not None:
        # The address was never confirmed, so the earlier sign-up proves nothing. Replace all of
        # it with this one; only the inbox owner can finish either.
        if not ratelimit.hit(
            db, f"register:verify:{existing.email.lower()}", limit=3, window=timedelta(hours=1)
        ):
            db.commit()
            return Message(message=REGISTERED)
        contact = db.get(UserContact, existing.id)
        if contact is not None:
            db.delete(contact)
        if phone:
            db.add(UserContact(user_id=existing.id, phone_ciphertext=encrypt(phone)))
        privacy = db.get(ProfilePrivacy, existing.id)
        if privacy is not None:
            db.delete(privacy)
        db.flush()
        db.add(ProfilePrivacy(user_id=existing.id))
        _expire_tokens(db, existing.id, "password_reset")
        existing.username = body.username
        existing.display_name = body.display_name
        existing.country = body.country
        existing.password_hash = hash_password(body.password)
        _expire_tokens(db, existing.id, "email_verification")
        raw = _issue(db, existing, "email_verification", timedelta(hours=s.verification_hours))
        db.commit()
        tasks.add_task(
            mailer.send,
            templates.verify_email(
                existing.email, _link("/verify-email", raw), s.verification_hours
            ),
        )
        return Message(message=REGISTERED)

    user = User(
        username=body.username,
        display_name=body.display_name,
        email=body.email,
        country=body.country,
        password_hash=hash_password(body.password),
        current_level_id=1,
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        return Message(message=REGISTERED)
    db.add(ProfilePrivacy(user_id=user.id))
    if phone:
        db.add(UserContact(user_id=user.id, phone_ciphertext=encrypt(phone)))

    if body.invitation_token:
        invitation = db.execute(
            select(Invitation)
            .where(Invitation.token_hash == hash_token(body.invitation_token))
            .with_for_update()
        ).scalar_one_or_none()
        if (
            invitation
            and invitation.used_at is None
            and invitation.revoked_at is None
            and invitation.expires_at > now()
        ):
            invitation.used_at = now()
            invitation.used_by_user_id = user.id

    raw = _issue(db, user, "email_verification", timedelta(hours=s.verification_hours))
    audit.record(
        db, actor=user.id, action="account.register", target_type="user", target_id=user.id
    )
    db.commit()
    tasks.add_task(
        mailer.send,
        templates.verify_email(user.email, _link("/verify-email", raw), s.verification_hours),
    )
    return Message(message=REGISTERED)


@router.post("/verify-email", response_model=Message, operation_id="verifyEmail")
def verify_email(body: VerifyEmailRequest, request: Request, db: Db) -> Message:
    ratelimit.enforce(db, f"verify:ip:{_ip(request)}", limit=30, window=timedelta(minutes=15))
    token = db.execute(
        select(AuthToken).where(
            AuthToken.token_hash == hash_token(body.token),
            AuthToken.purpose == "email_verification",
        )
    ).scalar_one_or_none()
    if token is None:
        raise ApiError(400, "This link isn't valid. Request a new one.", code="invalid_token")
    user = db.get(User, token.user_id)
    if user is None:
        raise ApiError(400, "This link isn't valid. Request a new one.", code="invalid_token")
    # Opening the same link twice (for example after an email preview) is harmless.
    if user.email_verified_at is not None:
        return Message(message="Your email is confirmed. You can sign in.")
    if token.used_at is not None or token.expires_at <= now():
        raise ApiError(400, "This link has expired. Request a new one.", code="expired_token")
    token.used_at = now()
    user.email_verified_at = now()
    if user.account_status == "pending_verification":
        user.account_status = "active"
    audit.record(
        db, actor=user.id, action="account.verify_email", target_type="user", target_id=user.id
    )
    db.commit()
    return Message(message="Your email is confirmed. You can sign in.")


@router.post(
    "/resend-verification",
    status_code=202,
    response_model=Message,
    operation_id="resendVerification",
)
def resend_verification(
    body: EmailOnlyRequest, request: Request, db: Db, mailer: MailerDep, tasks: BackgroundTasks
) -> Message:
    s = get_settings()
    ratelimit.enforce(db, f"resend:ip:{_ip(request)}", limit=10, window=timedelta(hours=1))
    if not ratelimit.hit(
        db, f"resend:email:{body.email.lower()}", limit=3, window=timedelta(hours=1)
    ):
        db.commit()
        return Message(message=RESENT)
    user = _by_email(db, body.email)
    if user is not None and user.email_verified_at is None:
        raw = _issue(db, user, "email_verification", timedelta(hours=s.verification_hours))
        tasks.add_task(
            mailer.send,
            templates.verify_email(user.email, _link("/verify-email", raw), s.verification_hours),
        )
    db.commit()
    return Message(message=RESENT)


@router.post("/login", response_model=SignedIn, operation_id="login")
def login(body: LoginRequest, request: Request, response: Response, db: Db) -> SignedIn:
    ident = body.identifier.strip().lower()
    ratelimit.enforce(db, f"login:ip:{_ip(request)}", limit=30, window=timedelta(minutes=15))
    ratelimit.enforce(db, f"login:id:{ident}", limit=10, window=timedelta(minutes=15))
    user = db.execute(
        select(User).where(or_(func.lower(User.email) == ident, func.lower(User.username) == ident))
    ).scalar_one_or_none()
    if not verify_password(user.password_hash if user else None, body.password) or user is None:
        db.commit()
        raise ApiError(
            401, "That email or username and password don't match.", code="invalid_credentials"
        )
    if user.account_status == "pending_verification":
        raise ApiError(
            403,
            "Confirm your email address first. Check your inbox for the link.",
            code="email_not_verified",
        )
    if user.account_status in ("suspended", "closed"):
        raise ApiError(
            403, "This account can't sign in. Contact support for help.", code="account_unavailable"
        )
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(body.password)
    start_session(db, user, request, response)
    db.commit()
    return SignedIn(user=me_view(db, user))


@router.post("/logout", status_code=204, operation_id="logout")
def logout(current: Member, response: Response, db: Db) -> None:
    current.session.revoked_at = now()
    db.commit()
    clear_cookie(response)


@router.post(
    "/forgot-password", status_code=202, response_model=Message, operation_id="forgotPassword"
)
def forgot_password(
    body: EmailOnlyRequest, request: Request, db: Db, mailer: MailerDep, tasks: BackgroundTasks
) -> Message:
    s = get_settings()
    ratelimit.enforce(db, f"forgot:ip:{_ip(request)}", limit=10, window=timedelta(hours=1))
    if not ratelimit.hit(
        db, f"forgot:email:{body.email.lower()}", limit=3, window=timedelta(hours=1)
    ):
        db.commit()
        return Message(message=RESET_SENT)
    user = _by_email(db, body.email)
    if user is not None and user.account_status != "closed":
        raw = _issue(db, user, "password_reset", timedelta(minutes=s.reset_minutes))
        tasks.add_task(
            mailer.send,
            templates.reset_password(
                user.email, user.display_name, _link("/reset-password", raw), s.reset_minutes
            ),
        )
    db.commit()
    return Message(message=RESET_SENT)


@router.post("/reset-password", response_model=Message, operation_id="resetPassword")
def reset_password(
    body: ResetPasswordRequest, request: Request, db: Db, mailer: MailerDep, tasks: BackgroundTasks
) -> Message:
    ratelimit.enforce(db, f"reset:ip:{_ip(request)}", limit=20, window=timedelta(hours=1))
    token = db.execute(
        select(AuthToken)
        .where(
            AuthToken.token_hash == hash_token(body.token), AuthToken.purpose == "password_reset"
        )
        .with_for_update()
    ).scalar_one_or_none()
    if token is None or token.used_at is not None or token.expires_at <= now():
        raise ApiError(
            400,
            "This link has expired or was already used. Request a new one.",
            code="invalid_token",
        )
    user = db.get(User, token.user_id)
    if user is None:
        raise ApiError(
            400,
            "This link has expired or was already used. Request a new one.",
            code="invalid_token",
        )
    problem = password_problem(body.new_password, username=user.username, email=user.email)
    if problem:
        raise ApiError(422, "Some fields need attention.", fields={"new_password": problem})
    _expire_tokens(db, user.id, "password_reset")
    user.password_hash = hash_password(body.new_password)
    if user.email_verified_at is None:
        user.email_verified_at = now()
        if user.account_status == "pending_verification":
            user.account_status = "active"
    revoke_all(db, user.id)
    audit.record(
        db, actor=user.id, action="account.reset_password", target_type="user", target_id=user.id
    )
    db.commit()
    tasks.add_task(mailer.send, templates.password_changed(user.email, user.display_name))
    return Message(message="Your password has been changed. Sign in with your new password.")


@router.post("/change-password", status_code=204, operation_id="changePassword")
def change_password(
    body: ChangePasswordRequest, current: Member, db: Db, mailer: MailerDep, tasks: BackgroundTasks
) -> None:
    user = current.user
    ratelimit.enforce(db, f"change:user:{user.id}", limit=10, window=timedelta(hours=1))
    if not verify_password(user.password_hash, body.current_password):
        db.commit()
        raise ApiError(
            400,
            "Your current password isn't right.",
            fields={"current_password": "Your current password isn't right."},
        )
    problem = password_problem(body.new_password, username=user.username, email=user.email)
    if problem:
        raise ApiError(422, "Some fields need attention.", fields={"new_password": problem})
    user.password_hash = hash_password(body.new_password)
    _expire_tokens(db, user.id, "password_reset")
    revoke_all(db, user.id, except_session=current.session.id)
    audit.record(
        db, actor=user.id, action="account.change_password", target_type="user", target_id=user.id
    )
    db.commit()
    tasks.add_task(mailer.send, templates.password_changed(user.email, user.display_name))


def _device(user_agent: str | None) -> str | None:
    if not user_agent:
        return None
    ua = user_agent.lower()
    browser = next(
        (
            b
            for k, b in (
                ("edg/", "Edge"),
                ("opr/", "Opera"),
                ("firefox", "Firefox"),
                ("chrome", "Chrome"),
                ("safari", "Safari"),
            )
            if k in ua
        ),
        "Browser",
    )
    system = next(
        (
            s
            for k, s in (
                ("android", "Android"),
                ("iphone", "iPhone"),
                ("ipad", "iPad"),
                ("windows", "Windows"),
                ("mac os", "Mac"),
                ("linux", "Linux"),
            )
            if k in ua
        ),
        None,
    )
    return f"{browser} on {system}" if system else browser


def _network(ip: str | None) -> str | None:
    if not ip:
        return None
    return ".".join(ip.split(".")[:2]) + ".x.x" if "." in ip else ":".join(ip.split(":")[:2]) + ":…"


@router.get("/sessions", response_model=SessionList, operation_id="listSessions")
def list_sessions(current: Member, db: Db) -> SessionList:
    rows = db.execute(
        select(UserSession)
        .where(
            UserSession.user_id == current.user.id,
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > now(),
        )
        .order_by(UserSession.last_seen_at.desc())
    ).scalars()
    return SessionList(
        items=[
            SessionItem(
                id=s.id,
                created_at=s.created_at,
                last_seen_at=s.last_seen_at,
                expires_at=s.expires_at,
                device=_device(s.user_agent),
                approximate_location=_network(str(s.ip_address) if s.ip_address else None),
                current=s.id == current.session.id,
            )
            for s in rows
        ]
    )


@router.delete("/sessions/{session_id}", status_code=204, operation_id="revokeSession")
def revoke_session(session_id: uuid.UUID, current: Member, db: Db, response: Response) -> None:
    s = db.get(UserSession, session_id)
    if s is None or s.user_id != current.user.id or s.revoked_at is not None:
        raise ApiError(404, "That session wasn't found.")
    s.revoked_at = now()
    db.commit()
    if s.id == current.session.id:
        clear_cookie(response)


@router.post("/sessions/revoke-others", status_code=204, operation_id="revokeOtherSessions")
def revoke_other_sessions(current: Member, db: Db) -> None:
    revoke_all(db, current.user.id, except_session=current.session.id)
    db.commit()
