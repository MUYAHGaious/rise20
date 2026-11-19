"""Fictional demo data for local development and review.

    uv run python -m app.seed

Creates three staff accounts and one GENESIS board with fictional members,
reviews, chat messages and an announcement. Every email ends in
@example.test. In production it runs only when RISE20_SEED_PASSWORD is set
(at least 20 characters), so a public test server never uses the password below.

Demo sign-ins (development only; all use the password below):
    superadmin@example.test   super administrator
    admin@example.test        administrator
    admin2@example.test       administrator (second approver)
    moderator@example.test    moderator
    prisca@example.test       member, seat 9
"""

import os
import sys
import uuid
from datetime import UTC, datetime
from typing import Final

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings
from app.db.models import (
    Announcement,
    ChatChannel,
    ChatMessage,
    GroupReviewer,
    ProfilePrivacy,
    ReviewType,
    StatusReview,
    User,
    UserContact,
)
from app.db.session import get_engine
from app.modules.board.service import apply_assignment, create_group
from app.modules.notifications.service import notify
from app.security.crypto import encrypt, lookup_hash
from app.security.passwords import hash_password

DEMO_PASSWORD: Final = "rise20 demo pass phrase"  # noqa: S105 - fictional demo accounts only

STAFF: Final = [
    ("superadmin", "Sam Admin", "superadmin@example.test", "super_administrator"),
    ("admin", "Ada Admin", "admin@example.test", "administrator"),
    ("admin2", "Ben Admin", "admin2@example.test", "administrator"),
    ("moderator", "Mo Moderator", "moderator@example.test", "moderator"),
]

# seat index -> (username, display name, email, review status or None)
MEMBERS: Final = {
    1: ("esther", "Esther Mbah", "esther@example.test", "confirmed"),
    2: ("joel", "Joel Fon", "joel@example.test", "confirmed"),
    3: ("clarisse", "Clarisse Ewane", "clarisse@example.test", "confirmed"),
    4: ("brice", "Brice Nana", "brice@example.test", "confirmed"),
    5: ("linda", "Linda Achu", "linda@example.test", "confirmed"),
    6: ("samuel", "Samuel Tchoua", "samuel@example.test", "confirmed"),
    7: ("aicha", "Aïcha Bello", "aicha@example.test", "pending"),
    8: ("kevin", "Kevin Ngu", "kevin@example.test", "confirmed"),
    9: ("prisca", "Prisca Manga", "prisca@example.test", "confirmed"),
    11: ("yves", "Yves Ondoa", "yves@example.test", "pending"),
    12: ("grace", "Grâce Atangana", "grace@example.test", "pending"),
    14: ("junior", "Junior Tabi", "junior@example.test", "declined"),
    15: ("mireille", "Mireille Ebode", "mireille@example.test", "confirmed"),
}


def _user(db: Session, username: str, name: str, email: str, role: str, phone_suffix: int) -> User:
    existing = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if existing is not None:
        return existing
    user = User(
        username=username,
        display_name=name,
        email=email,
        country="CM",
        password_hash=hash_password(_password()),
        account_status="active",
        email_verified_at=datetime.now(UTC),
        role=role,
        current_level_id=1,
    )
    db.add(user)
    db.flush()
    phone = f"+23769000{phone_suffix:04d}"
    db.add(
        UserContact(
            user_id=user.id,
            phone_ciphertext=encrypt(phone),
            phone_lookup=lookup_hash(phone, "phone"),
        )
    )
    db.add(ProfilePrivacy(user_id=user.id))
    return user


def seed(db: Session) -> None:
    staff = {u: _user(db, u, n, e, r, 9000 + i) for i, (u, n, e, r) in enumerate(STAFF)}
    admin = staff["admin"]
    if db.execute(select(ChatChannel)).first() is not None:
        print("Demo data already present; staff accounts checked.")
        db.commit()
        return

    group = create_group(
        db, name="GENESIS Board 1", level_code="GENESIS", actor=admin.id, reason="Demo board"
    )
    members: dict[int, User] = {}
    for seat_index, (username, name, email, _) in MEMBERS.items():
        members[seat_index] = _user(db, username, name, email, "member", seat_index)
        apply_assignment(
            db,
            group_id=group.id,
            seat_index=seat_index,
            user_id=members[seat_index].id,
            actor=admin.id,
            approver=staff["admin2"].id,
            reason="Demo seating",
        )

    legend = members[1]
    db.add(GroupReviewer(group_id=group.id, user_id=legend.id, granted_by=admin.id))
    welcomed = db.execute(
        select(ReviewType).where(ReviewType.code == "member_welcomed")
    ).scalar_one()
    now = datetime.now(UTC)
    for seat_index, (_, _, _, status) in MEMBERS.items():
        if seat_index == 1:
            continue
        member = members[seat_index]
        decided = status != "pending"
        db.add(
            StatusReview(
                group_id=group.id,
                seat_index=seat_index,
                subject_user_id=member.id,
                review_type_id=welcomed.id,
                status=status,
                requested_by=legend.id,
                decided_by=legend.id if decided else None,
                decided_at=now if decided else None,
                decision_reason="Did not attend the welcome call" if status == "declined" else None,
            )
        )
    for position_index, (_, _, _, status) in MEMBERS.items():
        from app.db.models import GroupPosition

        pos = db.execute(
            select(GroupPosition).where(
                GroupPosition.group_id == group.id, GroupPosition.seat_index == position_index
            )
        ).scalar_one()
        pos.status = "confirmed" if position_index == 1 else status
    legend_pos = members[1]
    privacy = db.get(ProfilePrivacy, legend_pos.id)
    if privacy is not None:
        privacy.whatsapp_visibility = "group"
        privacy.directory_listed = True
    contact = db.get(UserContact, legend_pos.id)
    if contact is not None:
        contact.whatsapp_ciphertext = encrypt("+237690000001")

    channel = db.execute(select(ChatChannel).where(ChatChannel.group_id == group.id)).scalar_one()
    lines = [
        (1, "Good morning everyone! Welcome to our newest members."),
        (12, "Thank you, happy to be here."),
        (2, "Reminder: the community call is on Thursday at 18:00."),
        (5, "I'll share the notes after the call."),
    ]
    for seq, (seat_index, body) in enumerate(lines, start=1):
        db.add(
            ChatMessage(
                channel_id=channel.id,
                seq=seq,
                sender_user_id=members[seat_index].id,
                client_message_id=uuid.uuid4(),
                body=body,
            )
        )
    channel.last_seq = len(lines)

    db.add(
        Announcement(
            title="Welcome to RISE 20",
            body="This is a demonstration environment with fictional members.",
            created_by=admin.id,
            published_at=now,
        )
    )
    notify(
        db,
        members[9].id,
        "review.confirmed",
        email=False,
        review="Member welcomed",
        by="Esther Mbah",
        reason="",
    )
    db.commit()
    print("Demo data created. Sign-ins are listed at the top of app/seed.py.")


def _password() -> str:
    """The demo sign-in password: the server's own when set, else the development one."""
    return os.environ.get("RISE20_SEED_PASSWORD") or DEMO_PASSWORD


def main() -> None:
    if (
        get_settings().environment == "production"
        and len(os.environ.get("RISE20_SEED_PASSWORD", "")) < 20
    ):
        sys.exit(
            "Refusing to load demo data in production without RISE20_SEED_PASSWORD (20+ characters)."
        )
    with sessionmaker(bind=get_engine(), expire_on_commit=False)() as db:
        seed(db)


if __name__ == "__main__":
    main()
