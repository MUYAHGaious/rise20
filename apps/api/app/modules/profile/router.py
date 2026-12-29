"""The signed-in member's own profile, privacy, preferences and account closure."""

from typing import Final

from fastapi import APIRouter
from sqlalchemy import select

from app import audit
from app.db.models import (
    AccountClosureRequest,
    ConsentEvent,
    NotificationPreference,
    ProfilePrivacy,
    UserContact,
)
from app.errors import ApiError
from app.modules.profile.views import me_view
from app.schemas.profile import (
    ClosureRequestCreate,
    ClosureRequestOut,
    ConsentHistory,
    ConsentHistoryItem,
    Me,
    NotificationPreferences,
    PrivacySettings,
    UpdateNotificationPreferences,
    UpdatePrivacyRequest,
    UpdateProfileRequest,
)
from app.schemas.profile import NotificationPreference as PreferenceOut
from app.security.crypto import encrypt, lookup_hash
from app.security.phones import normalise_phone
from app.security.sessions import Db, Member, now

router = APIRouter(prefix="/me", tags=["profile"])

# Event types members can receive by email, with defaults. Security notices cannot be turned off (PRD §14).
EMAIL_EVENTS: Final = {
    "security.new_sign_in": (True, False),
    "account.status": (True, False),
    "review.decided": (True, True),
    "group.assigned": (True, True),
    "level.updated": (True, True),
    "moderation.outcome": (True, True),
    "announcement": (True, True),
    "chat.digest": (False, True),
}


@router.get("", response_model=Me, operation_id="getMe")
def get_me(current: Member, db: Db) -> Me:
    return me_view(db, current.user)


@router.patch("", response_model=Me, operation_id="updateMe")
def update_me(body: UpdateProfileRequest, current: Member, db: Db) -> Me:
    user = current.user
    sent = body.model_fields_set
    if "display_name" in sent and body.display_name:
        user.display_name = body.display_name
    if "country" in sent and body.country:
        user.country = body.country
    if "locale" in sent and body.locale:
        user.locale = body.locale
    if "auto_join_next_board" in sent and body.auto_join_next_board is not None:
        if body.auto_join_next_board != user.auto_join_next_board:
            user.auto_join_next_board = body.auto_join_next_board
            audit.record(
                db,
                actor=user.id,
                action="profile.auto_join_updated",
                target_type="user",
                target_id=user.id,
                reason="Member updated auto-join next board setting",
                metadata={"enabled": body.auto_join_next_board},
            )
        if user.auto_join_next_board:
            from app.modules.board.gifting import decide_upgrade_offer, pending_upgrade_offer

            offer = pending_upgrade_offer(db, user.id)
            if offer is not None:
                try:
                    db.flush()
                    decide_upgrade_offer(
                        db, offer.id, decision="accept", actor=user.id, auto_joined=True
                    )
                except ApiError:
                    pass
    if sent & {"phone", "whatsapp"}:
        contact = db.get(UserContact, user.id) or UserContact(user_id=user.id)
        fields: dict[str, str] = {}
        for name in ("phone", "whatsapp"):
            if name not in sent:
                continue
            raw: str | None = getattr(body, name)
            if raw is None or not raw.strip():
                if name == "phone":
                    fields[name] = (
                        "A phone number is required. You can change it, but not remove it."
                    )
                    continue
                setattr(contact, f"{name}_ciphertext", None)
                continue
            e164 = normalise_phone(raw, user.country)
            if e164 is None:
                fields[name] = "Enter a valid phone number, like +237 6XX XX XX XX."
                continue
            if name == "phone":
                lookup = lookup_hash(e164, "phone")
                owner = db.execute(
                    select(UserContact.user_id).where(UserContact.phone_lookup == lookup)
                ).scalar_one_or_none()
                if owner is not None and owner != user.id:
                    fields[name] = "This phone number is already used by another account."
                    continue
                contact.phone_lookup = lookup
            setattr(contact, f"{name}_ciphertext", encrypt(e164))
        if fields:
            raise ApiError(422, "Some fields need attention.", fields=fields)
        contact.updated_at = now()
        db.merge(contact)
    user.updated_at = now()
    db.commit()
    return me_view(db, user)


def _privacy(db: Db, user_id: object) -> ProfilePrivacy:
    row = db.get(ProfilePrivacy, user_id)
    if row is None:
        row = ProfilePrivacy(user_id=user_id)
        db.add(row)
        db.flush()
        db.refresh(row)
    return row


def _privacy_view(p: ProfilePrivacy) -> PrivacySettings:
    return PrivacySettings(
        phone=p.phone_visibility,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
        whatsapp=p.whatsapp_visibility,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
        email=p.email_visibility,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
        country=p.country_visibility,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
        directory_listed=p.directory_listed,
    )


@router.get("/privacy", response_model=PrivacySettings, operation_id="getPrivacy")
def get_privacy(current: Member, db: Db) -> PrivacySettings:
    view = _privacy_view(_privacy(db, current.user.id))
    db.commit()
    return view


@router.patch("/privacy", response_model=PrivacySettings, operation_id="updatePrivacy")
def update_privacy(body: UpdatePrivacyRequest, current: Member, db: Db) -> PrivacySettings:
    p = _privacy(db, current.user.id)
    for field in ("phone", "whatsapp", "email", "country"):
        new = getattr(body, field)
        old = getattr(p, f"{field}_visibility")
        if new is not None and new != old:
            setattr(p, f"{field}_visibility", new)
            db.add(ConsentEvent(user_id=current.user.id, field=field, old_value=old, new_value=new))
    if body.directory_listed is not None and body.directory_listed != p.directory_listed:
        db.add(
            ConsentEvent(
                user_id=current.user.id,
                field="directory",
                old_value=str(p.directory_listed).lower(),
                new_value=str(body.directory_listed).lower(),
            )
        )
        p.directory_listed = body.directory_listed
    p.updated_at = now()
    db.commit()
    return _privacy_view(p)


@router.get("/privacy/history", response_model=ConsentHistory, operation_id="getPrivacyHistory")
def privacy_history(current: Member, db: Db) -> ConsentHistory:
    rows = db.execute(
        select(ConsentEvent)
        .where(ConsentEvent.user_id == current.user.id)
        .order_by(ConsentEvent.created_at.desc())
        .limit(100)
    ).scalars()
    return ConsentHistory(
        items=[
            ConsentHistoryItem.model_validate(
                {
                    "field": r.field,
                    "old_value": r.old_value,
                    "new_value": r.new_value,
                    "created_at": r.created_at,
                }
            )
            for r in rows
        ]
    )


def _preferences(db: Db, user_id: object) -> NotificationPreferences:
    saved = {
        r.event_type: r.email_enabled
        for r in db.execute(
            select(NotificationPreference).where(NotificationPreference.user_id == user_id)
        ).scalars()
    }
    return NotificationPreferences(
        items=[
            PreferenceOut(
                event_type=event,
                email_enabled=saved.get(event, default) if can else True,
                can_disable=can,
            )
            for event, (default, can) in EMAIL_EVENTS.items()
        ]
    )


@router.get(
    "/notification-preferences",
    response_model=NotificationPreferences,
    operation_id="getNotificationPreferences",
)
def get_preferences(current: Member, db: Db) -> NotificationPreferences:
    return _preferences(db, current.user.id)


@router.patch(
    "/notification-preferences",
    response_model=NotificationPreferences,
    operation_id="updateNotificationPreferences",
)
def update_preferences(
    body: UpdateNotificationPreferences, current: Member, db: Db
) -> NotificationPreferences:
    unknown = [c.event_type for c in body.items if c.event_type not in EMAIL_EVENTS]
    if unknown:
        raise ApiError(422, "Unknown notification type.", fields={"items": ", ".join(unknown)})
    for change in body.items:
        _, can = EMAIL_EVENTS[change.event_type]
        if not can:
            continue
        db.merge(
            NotificationPreference(
                user_id=current.user.id,
                event_type=change.event_type,
                email_enabled=change.email_enabled,
                updated_at=now(),
            )
        )
    db.commit()
    return _preferences(db, current.user.id)


@router.post(
    "/closure-request",
    status_code=202,
    response_model=ClosureRequestOut,
    operation_id="requestAccountClosure",
)
def request_closure(body: ClosureRequestCreate, current: Member, db: Db) -> ClosureRequestOut:
    pending = db.execute(
        select(AccountClosureRequest).where(
            AccountClosureRequest.user_id == current.user.id,
            AccountClosureRequest.status == "pending",
        )
    ).scalar_one_or_none()
    if pending is not None:
        raise ApiError(409, "You already asked to close your account. The team will be in touch.")
    req = AccountClosureRequest(user_id=current.user.id, reason=body.reason)
    db.add(req)
    db.flush()
    audit.record(
        db,
        actor=current.user.id,
        action="account.request_closure",
        target_type="user",
        target_id=current.user.id,
    )
    db.commit()
    db.refresh(req)
    return ClosureRequestOut(id=req.id, status=req.status, created_at=req.created_at)  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
