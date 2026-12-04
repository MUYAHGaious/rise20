"""Registration, email verification, sign-in, password recovery and sessions (PRD §11).

Every answer that could reveal whether an email is registered is identical
either way: same status, same message, and the same password-hashing work.
"""

import ipaddress
import secrets
import uuid
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import audit
from app.config import get_settings
from app.db.models import (
    AppConfig,
    AuthToken,
    Invitation,
    OtpCode,
    ProfilePrivacy,
    SignupDevice,
    User,
    UserContact,
    UserSession,
)
from app.errors import ApiError
from app.mail import templates
from app.mail.sender import Mailer, get_mailer
from app.modules.board.service import auto_seat
from app.modules.notifications.service import notify
from app.modules.profile.views import me_view
from app.schemas.auth import (
    ChangePasswordRequest,
    EmailOnlyRequest,
    LoginRequest,
    OtpRequest,
    OtpVerifyRequest,
    RegisterRequest,
    ResetPasswordRequest,
    SessionItem,
    SessionList,
    SignedIn,
    VerifyEmailRequest,
)
from app.schemas.common import Message
from app.security import ratelimit
from app.security.crypto import decrypt, encrypt, lookup_hash
from app.security.passwords import hash_password, needs_rehash, password_problem, verify_password
from app.security.phones import normalise_phone
from app.security.sessions import Db, Member, clear_cookie, now, revoke_all, start_session
from app.security.tokens import hash_token, new_token

router = APIRouter(prefix="/auth", tags=["auth"])
MailerDep = Annotated[Mailer, Depends(get_mailer)]

REGISTERED = "Thanks. Check your email for a link to confirm your address."
RESET_SENT = "If an account uses that address, we've sent a link to choose a new password."
RESENT = "If that address needs confirming, we've sent a new link."


def _checked_ip(request: Request) -> str | None:
    """The proxy-aware client address, or None if it isn't a real IP address."""
    ip = _ip(request)
    try:
        return str(ipaddress.ip_network(ip, strict=False).network_address)
    except ValueError:
        return None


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


def _has_live_link(db: Db, user_id: uuid.UUID) -> bool:
    """True while an unconfirmed sign-up still has an unexpired confirmation link."""
    return (
        db.execute(
            select(AuthToken.id).where(
                AuthToken.user_id == user_id,
                AuthToken.purpose == "email_verification",
                AuthToken.used_at.is_(None),
                AuthToken.expires_at > now(),
            )
        ).first()
        is not None
    )


def _by_email(db: Db, email: str) -> User | None:
    return db.execute(
        select(User).where(func.lower(User.email) == email.lower())
    ).scalar_one_or_none()


def _generate_otp() -> str:
    """Generate a 6-digit one-time login code."""
    return f"{secrets.randbelow(10**6):06d}"


DEVICE_COOKIE = "__Host-rise20_device"
DEVICE_HEADER = "x-rise20-device"


def _flag(db: Db, key: str, default: bool) -> bool:
    row = db.get(AppConfig, key)
    return bool(row.value) if row is not None else default


def _device_marker(request: Request) -> str | None:
    """The browser's marker, from its cookie or (if cookies were cleared) local storage."""
    marker = request.cookies.get(DEVICE_COOKIE) or request.headers.get(DEVICE_HEADER)
    return marker if marker and 20 <= len(marker) <= 200 else None


def _device_taken(db: Db, marker: str | None, *, except_user: uuid.UUID | None) -> bool:
    """True if this browser already created an account that went past sign-up."""
    if marker is None:
        return False
    stmt = (
        select(SignupDevice.user_id)
        .join(User, User.id == SignupDevice.user_id)
        .where(
            SignupDevice.device_hash == hash_token(marker),
            SignupDevice.released_at.is_(None),
            User.account_status != "pending_verification",
        )
    )
    if except_user is not None:
        stmt = stmt.where(SignupDevice.user_id != except_user)
    return db.execute(stmt.limit(1)).first() is not None


def _device_used_by_other(db: Db, user_id: uuid.UUID) -> bool:
    """True if a browser this account signed up from already holds another confirmed account."""
    mine = select(SignupDevice.device_hash).where(
        SignupDevice.user_id == user_id, SignupDevice.released_at.is_(None)
    )
    stmt = (
        select(SignupDevice.user_id)
        .join(User, User.id == SignupDevice.user_id)
        .where(
            SignupDevice.device_hash.in_(mine),
            SignupDevice.user_id != user_id,
            SignupDevice.released_at.is_(None),
            User.account_status != "pending_verification",
        )
    )
    return db.execute(stmt.limit(1)).first() is not None


def confirm_account(
    db: Session, user: User, *, actor: uuid.UUID, action: str, reason: str | None = None
) -> None:
    """Marks the email confirmed and the account active, with the same checks whether the member
    used the email link or an administrator confirmed them. Unused confirmation links expire."""
    contact = db.get(UserContact, user.id)
    phone = decrypt(contact.phone_ciphertext) if contact is not None else None
    if contact is not None and phone is not None and contact.phone_lookup is None:
        if _phone_owner(db, phone) is not None:
            raise ApiError(
                409,
                "This phone number was claimed by another account before this one was confirmed. "
                "Contact support.",
                code="phone_taken",
            )
        contact.phone_lookup = lookup_hash(phone, "phone")
    # Several unconfirmed sign-ups from one browser: only the first one confirmed counts.
    if _flag(db, "registration.one_account_per_device", True) and _device_used_by_other(
        db, user.id
    ):
        raise ApiError(
            403,
            "An account was already created on this device. Only one account is allowed per device. "
            "If you think this is wrong, contact support.",
            code="device_has_account",
        )
    db.execute(
        update(AuthToken)
        .where(
            AuthToken.user_id == user.id,
            AuthToken.purpose == "email_verification",
            AuthToken.used_at.is_(None),
        )
        .values(used_at=now())
    )
    user.email_verified_at = now()
    if user.account_status == "pending_verification":
        user.account_status = "active"
        # An invited member is placed on a board automatically: no staff action needed.
        db.flush()
        auto_seat(db, user, actor=actor)
    audit.record(
        db, actor=actor, action=action, target_type="user", target_id=user.id, reason=reason
    )


def _set_device(response: Response, marker: str) -> None:
    response.set_cookie(
        DEVICE_COOKIE,
        marker,
        max_age=10 * 365 * 24 * 3600,
        path="/",
        secure=True,
        httponly=True,
        samesite="lax",
    )
    response.headers["X-Rise20-Device"] = marker


def _valid_invitation(db: Db, token: str | None) -> Invitation | None:
    if not token:
        return None
    invitation = db.execute(
        select(Invitation).where(Invitation.token_hash == hash_token(token)).with_for_update()
    ).scalar_one_or_none()
    if (
        invitation is None
        or invitation.used_at is not None
        or invitation.revoked_at is not None
        or invitation.expires_at <= now()
    ):
        return None
    return invitation


def _phone_owner(db: Db, phone: str) -> uuid.UUID | None:
    return db.execute(
        select(UserContact.user_id).where(UserContact.phone_lookup == lookup_hash(phone, "phone"))
    ).scalar_one_or_none()


@router.post("/register", status_code=202, response_model=Message, operation_id="register")
def register(
    body: RegisterRequest,
    request: Request,
    response: Response,
    db: Db,
    mailer: MailerDep,
    tasks: BackgroundTasks,
) -> Message:
    s = get_settings()
    ratelimit.enforce(db, f"register:ip:{_ip(request)}", limit=10, window=timedelta(hours=1))

    # Invitation-only sign-up (setting registration.invitation_only, on by default).
    invitation = _valid_invitation(db, body.invitation_token)
    if _flag(db, "registration.invitation_only", True) and invitation is None:
        raise ApiError(
            403,
            "You need a valid invitation link to join. Ask a member for a new one; links expire after 6 hours.",
            code="invitation_required",
        )

    existing = _by_email(db, body.email)
    unconfirmed = existing if existing is not None and existing.email_verified_at is None else None

    # One account per browser (setting registration.one_account_per_device, on by default).
    marker = _device_marker(request)
    if _flag(db, "registration.one_account_per_device", True) and _device_taken(
        db, marker, except_user=unconfirmed.id if unconfirmed else None
    ):
        raise ApiError(
            403,
            "An account was already created on this device. Only one account is allowed per device. "
            "If you think this is wrong, contact support.",
            code="device_has_account",
        )

    fields: dict[str, str] = {}
    problem = password_problem(body.password, username=body.username, email=body.email)
    if problem:
        fields["password"] = problem
    phone = normalise_phone(body.phone, body.country)
    if phone is None:
        fields["phone"] = "Enter a valid phone number, like +237 6XX XX XX XX."
    else:
        owner = _phone_owner(db, phone)
        if owner is not None and (unconfirmed is None or owner != unconfirmed.id):
            holder = db.get(User, owner)
            if (
                holder is not None
                and holder.account_status == "pending_verification"
                and not _has_live_link(db, holder.id)
            ):
                db.execute(
                    update(UserContact)
                    .where(UserContact.user_id == owner)
                    .values(phone_lookup=None)
                )
            else:
                fields["phone"] = "This phone number is already used by another account."
    username_owner = db.execute(
        select(User.id).where(func.lower(User.username) == body.username.lower())
    ).scalar_one_or_none()
    if username_owner is not None and (unconfirmed is None or username_owner != unconfirmed.id):
        # Usernames are public, so saying one is taken reveals nothing private.
        fields["username"] = "That username is taken. Try another."
    if fields:
        raise ApiError(422, "Some fields need attention.", fields=fields)
    assert phone is not None

    if existing is not None and unconfirmed is None:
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

    if unconfirmed is not None:
        # The address was never confirmed, so the earlier sign-up proves nothing. Replace all of
        # it with this one; only the inbox owner can finish either.
        if not ratelimit.hit(
            db, f"register:verify:{unconfirmed.email.lower()}", limit=3, window=timedelta(hours=1)
        ):
            db.commit()
            return Message(message=REGISTERED)
        user = unconfirmed
        contact = db.get(UserContact, user.id)
        if contact is not None:
            db.delete(contact)
        privacy = db.get(ProfilePrivacy, user.id)
        if privacy is not None:
            db.delete(privacy)
        db.flush()
        _expire_tokens(db, user.id, "password_reset")
        _expire_tokens(db, user.id, "email_verification")
        user.username = body.username
        user.display_name = body.display_name
        user.country = body.country
        user.password_hash = hash_password(body.password)
    else:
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
        db.add(ProfilePrivacy(user_id=user.id))
        db.add(
            UserContact(
                user_id=user.id,
                phone_ciphertext=encrypt(phone),
                phone_lookup=lookup_hash(phone, "phone"),
            )
        )
        db.flush()
    except IntegrityError:
        db.rollback()
        raise ApiError(
            422,
            "Some fields need attention.",
            fields={"phone": "This phone number is already used by another account."},
        ) from None

    if invitation is not None:
        invitation.used_at = now()
        invitation.used_by_user_id = user.id
        # The inviter stays the member's upline for life, across board moves (§3).
        if user.upline_user_id is None and invitation.inviter_user_id != user.id:
            user.upline_user_id = invitation.inviter_user_id
        notify(db, invitation.inviter_user_id, "invitation.used", email=False)

    marker = marker or new_token()[0]
    if db.get(SignupDevice, (hash_token(marker), user.id)) is None:
        db.add(SignupDevice(device_hash=hash_token(marker), user_id=user.id))
    raw = _issue(db, user, "email_verification", timedelta(hours=s.verification_hours))
    audit.record(
        db,
        actor=user.id,
        action="account.register",
        target_type="user",
        target_id=user.id,
        metadata={"invitation": str(invitation.id)} if invitation else None,
    )
    db.commit()
    _set_device(response, marker)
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
    confirm_account(db, user, actor=user.id, action="account.verify_email")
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
    if needs_rehash(user.password_hash) and user.account_status == "active":
        user.password_hash = hash_password(body.password)
    return finish_sign_in(db, user, request, response)


def finish_sign_in(db: Session, user: User, request: Request, response: Response) -> SignedIn:
    """Status checks, the session cookie and the new-device alert, after the caller has proved
    who they are (by password, or by picking a fictional account in demo mode)."""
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

    # Recognise the browser, as large providers do: a long-lived random marker. A sign-in from
    # a browser this member has never used before triggers a security alert (PRD §14).
    marker = _device_marker(request) or new_token()[0]
    device = hash_token(marker)
    seen_before = db.execute(
        select(UserSession.id)
        .where(UserSession.user_id == user.id, UserSession.device_hash == device)
        .limit(1)
    ).first() or db.get(SignupDevice, (device, user.id))
    had_sessions = db.execute(
        select(UserSession.id).where(UserSession.user_id == user.id).limit(1)
    ).first()
    start_session(db, user, request, response, device_hash=device)
    if had_sessions and not seen_before:
        where = _network(_checked_ip(request))
        notify(
            db,
            user.id,
            "security.new_sign_in",
            device=_device(request.headers.get("user-agent")) or "a new device",
            where=where or "an unknown network",
        )
    db.commit()
    _set_device(response, marker)
    return SignedIn(user=me_view(db, user))


@router.post("/otp/request", status_code=202, response_model=Message, operation_id="requestOtp")
def request_otp(
    body: OtpRequest, request: Request, db: Db, mailer: MailerDep, tasks: BackgroundTasks
) -> Message:
    """Send a one-time login code to the member's email address."""
    s = get_settings()
    ratelimit.enforce(db, f"otp:ip:{_ip(request)}", limit=10, window=timedelta(hours=1))
    if not ratelimit.hit(db, f"otp:email:{body.email.lower()}", limit=3, window=timedelta(hours=1)):
        db.commit()
        return Message(message="A login code was sent to your email.")
    user = _by_email(db, body.email)
    if user is not None and user.account_status not in ("closed", "suspended"):
        code = _generate_otp()
        db.add(
            OtpCode(
                user_id=user.id,
                code_hash=hash_token(code),
                expires_at=now() + timedelta(minutes=s.reset_minutes),
            )
        )
        tasks.add_task(
            mailer.send,
            templates.otp_login(user.email, code, s.reset_minutes),
        )
    db.commit()
    return Message(message="A login code was sent to your email.")


@router.post("/otp/verify", response_model=SignedIn, operation_id="verifyOtp")
def verify_otp(body: OtpVerifyRequest, request: Request, response: Response, db: Db) -> SignedIn:
    """Verify a one-time login code and sign in the member."""
    ratelimit.enforce(db, f"otp_verify:ip:{_ip(request)}", limit=10, window=timedelta(minutes=15))
    ratelimit.enforce(
        db, f"otp_verify:email:{body.email.lower()}", limit=5, window=timedelta(minutes=15)
    )

    user = _by_email(db, body.email)
    if user is None:
        db.commit()
        raise ApiError(401, "Invalid login code.", code="invalid_otp")

    # Find a valid OTP code for this user
    stmt = (
        select(OtpCode)
        .where(
            OtpCode.user_id == user.id,
            OtpCode.code_hash == hash_token(body.code),
            OtpCode.used_at.is_(None),
            OtpCode.expires_at > now(),
        )
        .order_by(OtpCode.created_at.desc())
        .limit(1)
    )
    otp = db.execute(stmt).scalar_one_or_none()
    if otp is None:
        db.commit()
        raise ApiError(401, "Invalid login code.", code="invalid_otp")

    # Mark the code as used
    otp.used_at = now()
    db.commit()

    return finish_sign_in(db, user, request, response)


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
