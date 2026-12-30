"""Building the member's own view of their account."""

from sqlalchemy.orm import Session

from app.db.models import CommunityLevel, User, UserContact
from app.domain.initials import initials
from app.modules.board.gifting import confirmed_downline_count
from app.modules.common import avatar_url, member_ref
from app.schemas.common import LevelRef
from app.schemas.profile import Me
from app.security.crypto import decrypt
from app.security.phones import display_phone


def level_ref(db: Session, level_id: int | None) -> LevelRef | None:
    if level_id is None:
        return None
    level = db.get(CommunityLevel, level_id)
    return LevelRef(code=level.code, display_name=level.display_name) if level else None


def me_view(db: Session, user: User) -> Me:
    contact = db.get(UserContact, user.id)
    phone = decrypt(contact.phone_ciphertext) if contact else None
    whatsapp = decrypt(contact.whatsapp_ciphertext) if contact else None
    upline = db.get(User, user.upline_user_id) if user.upline_user_id else None
    return Me(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        initials=initials(user.display_name),
        avatar_url=avatar_url(user),
        email=user.email,
        email_verified=user.email_verified_at is not None,
        country=user.country,
        phone=display_phone(phone) if phone else None,
        whatsapp=display_phone(whatsapp) if whatsapp else None,
        role=user.role,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
        account_status=user.account_status,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
        level=level_ref(db, user.current_level_id),
        upline=member_ref(upline) if upline else None,
        downline_confirmed=confirmed_downline_count(db, user.id),
        auto_join_next_board=user.auto_join_next_board,
        locale=user.locale,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
    )
