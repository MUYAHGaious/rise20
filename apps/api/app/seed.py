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
from datetime import UTC, datetime, timedelta
from typing import Final

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings
from app.db.models import (
    AccountClosureRequest,
    Announcement,
    AssignmentProposal,
    ChatChannel,
    ChatMessage,
    CommunityGroup,
    CommunityLevel,
    GroupPosition,
    GroupReviewer,
    Invitation,
    ProfilePrivacy,
    Report,
    ReviewType,
    StatusEvent,
    StatusReview,
    SupportRequest,
    User,
    UserContact,
)
from app.db.session import get_engine
from app.modules.board.service import apply_assignment, create_group
from app.modules.notifications.service import notify
from app.security.crypto import encrypt, lookup_hash
from app.security.passwords import hash_password
from app.security.tokens import hash_token, new_token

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


# A second GENESIS board, half filled, with reviews still to decide.
BOARD2: Final = {
    1: ("herve", "Hervé Nkeng", "herve@example.test", "confirmed"),
    2: ("sandrine", "Sandrine Mbida", "sandrine@example.test", "confirmed"),
    3: ("patrick", "Patrick Eto", "patrick@example.test", "confirmed"),
    4: ("carine", "Carine Ndzi", "carine@example.test", "pending"),
    5: ("eric", "Éric Moukoko", "eric@example.test", "pending"),
    8: ("flore", "Flore Abena", "flore@example.test", "pending"),
}

# A complete IGNITE board: every seat filled and confirmed. (username, display name)
BOARD3: Final = [
    ("rose", "Rose Biyong"),
    ("daniel", "Daniel Kamga"),
    ("estherngo", "Esther Ngo"),
    ("thierry", "Thierry Fouda"),
    ("nadege", "Nadège Owona"),
    ("alain", "Alain Mballa"),
    ("viviane", "Viviane Essomba"),
    ("roland", "Roland Tsafack"),
    ("odile", "Odile Mengue"),
    ("bertrand", "Bertrand Nji"),
    ("laure", "Laure Ekambi"),
    ("simon", "Simon Abega"),
    ("jacqueline", "Jacqueline Onana"),
    ("guy", "Guy Nkoulou"),
    ("murielle", "Murielle Zang"),
]

# Members waiting for a seat; Paul is in a seat proposal waiting for a second administrator.
WAITING: Final = [
    ("paul", "Paul Ngono", "paul@example.test"),
    ("annie", "Annie Kouam", "annie@example.test"),
    ("blaise", "Blaise Toko", "blaise@example.test"),
    ("ines", "Inès Mvondo", "ines@example.test"),
]

# The fictional accounts testers can switch between in demo mode: (email, name, role, what to try).
DEMO_ACCOUNTS: Final = [
    (
        "superadmin@example.test",
        "Sam Admin",
        "Super administrator",
        "Everything, including who is staff",
    ),
    (
        "admin@example.test",
        "Ada Admin",
        "Administrator",
        "Boards, seat proposals, announcements, audit log",
    ),
    (
        "admin2@example.test",
        "Ben Admin",
        "Administrator, second approver",
        "Approve the seat proposal Ada made",
    ),
    (
        "moderator@example.test",
        "Mo Moderator",
        "Moderator",
        "Reports and support requests to handle",
    ),
    (
        "esther@example.test",
        "Esther Mbah",
        "Legend of GENESIS Board 1",
        "Decide the pending reviews on her board",
    ),
    (
        "prisca@example.test",
        "Prisca Manga",
        "Spark on GENESIS Board 1",
        "A typical member: board, chat, invitations",
    ),
    (
        "herve@example.test",
        "Hervé Nkeng",
        "Legend of GENESIS Board 2",
        "A half-filled board with reviews to decide",
    ),
    (
        "rose@example.test",
        "Rose Biyong",
        "Legend of IGNITE Board 1",
        "A complete board of 15 at the IGNITE level",
    ),
    (
        "paul@example.test",
        "Paul Ngono",
        "Member without a seat",
        "What a new member sees before being seated",
    ),
]


def _user(
    db: Session,
    username: str,
    name: str,
    email: str,
    role: str,
    phone_suffix: int,
    *,
    level_id: int = 1,
    verified: bool = True,
) -> User:
    existing = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if existing is not None:
        return existing
    user = User(
        username=username,
        display_name=name,
        email=email,
        country="CM",
        password_hash=hash_password(_password()),
        account_status="active" if verified else "pending_verification",
        email_verified_at=datetime.now(UTC) if verified else None,
        role=role,
        current_level_id=level_id,
    )
    db.add(user)
    db.flush()
    # 67 prefix: test phones are "69..." (random or fixed 690000xxx), so these never clash.
    phone = f"+23767000{phone_suffix:04d}"
    db.add(
        UserContact(
            user_id=user.id,
            phone_ciphertext=encrypt(phone),
            phone_lookup=lookup_hash(phone, "phone") if verified else None,
        )
    )
    db.add(ProfilePrivacy(user_id=user.id))
    return user


def seed(db: Session) -> None:
    staff = {u: _user(db, u, n, e, r, 9000 + i) for i, (u, n, e, r) in enumerate(STAFF)}
    admin = staff["admin"]
    # Guard on the demo board itself: every board has a chat channel, so a
    # ChatChannel alone does not mean the demo data is present.
    if (
        db.execute(select(CommunityGroup).where(CommunityGroup.name == "GENESIS Board 1")).first()
        is not None
    ):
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
    _more(db, staff, members, welcomed, channel)
    db.commit()
    print("Demo data created. Sign-ins are listed at the top of app/seed.py.")


def _seat(
    db: Session, group_id: uuid.UUID, seat_index: int, user: User, staff: dict[str, User]
) -> None:
    apply_assignment(
        db,
        group_id=group_id,
        seat_index=seat_index,
        user_id=user.id,
        actor=staff["admin"].id,
        approver=staff["admin2"].id,
        reason="Demo seating",
    )


def _set_status(db: Session, group_id: uuid.UUID, seat_index: int, status: str) -> None:
    db.execute(
        select(GroupPosition).where(
            GroupPosition.group_id == group_id, GroupPosition.seat_index == seat_index
        )
    ).scalar_one().status = status


def _review(
    db: Session,
    group_id: uuid.UUID,
    seat_index: int,
    user: User,
    legend: User,
    status: str,
    kind: ReviewType,
) -> None:
    decided = status != "pending"
    db.add(
        StatusReview(
            group_id=group_id,
            seat_index=seat_index,
            subject_user_id=user.id,
            review_type_id=kind.id,
            status=status,
            requested_by=legend.id,
            decided_by=legend.id if decided else None,
            decided_at=datetime.now(UTC) if decided else None,
        )
    )
    _set_status(db, group_id, seat_index, status)


def _more(
    db: Session,
    staff: dict[str, User],
    board1: dict[int, User],
    welcomed: ReviewType,
    channel1: ChatChannel,
) -> None:
    """Everything else the owners need to try every screen: more boards, people waiting for a
    seat, and something waiting in every admin queue."""
    admin, admin2, moderator = staff["admin"], staff["admin2"], staff["moderator"]
    ignite = db.execute(select(CommunityLevel).where(CommunityLevel.code == "IGNITE")).scalar_one()
    now = datetime.now(UTC)

    # GENESIS Board 2: half filled, three reviews waiting for its Legend.
    g2 = create_group(
        db, name="GENESIS Board 2", level_code="GENESIS", actor=admin.id, reason="Demo board"
    )
    b2: dict[int, User] = {}
    for i, (seat_index, (username, name, email, _)) in enumerate(BOARD2.items()):
        b2[seat_index] = _user(db, username, name, email, "member", 100 + i)
        _seat(db, g2.id, seat_index, b2[seat_index], staff)
    db.add(GroupReviewer(group_id=g2.id, user_id=b2[1].id, granted_by=admin.id))
    for seat_index, (_, _, _, status) in BOARD2.items():
        if seat_index != 1:
            _review(db, g2.id, seat_index, b2[seat_index], b2[1], status, welcomed)
    _set_status(db, g2.id, 1, "confirmed")

    # IGNITE Board 1: complete, everyone confirmed, members at the IGNITE level.
    g3 = create_group(
        db, name="IGNITE Board 1", level_code="IGNITE", actor=admin.id, reason="Demo board"
    )
    b3: dict[int, User] = {}
    for seat_index, (username, name) in enumerate(BOARD3, start=1):
        user = _user(
            db,
            username,
            name,
            f"{username}@example.test",
            "member",
            200 + seat_index,
            level_id=ignite.id,
        )
        b3[seat_index] = user
        _seat(db, g3.id, seat_index, user, staff)
        db.add(
            StatusEvent(
                subject_user_id=user.id,
                event_type="level.updated",
                old_status="GENESIS",
                new_status="IGNITE",
                actor_user_id=admin.id,
                reason="Completed GENESIS (demo)",
            )
        )
    for seat_index in range(2, 16):
        _review(db, g3.id, seat_index, b3[seat_index], b3[1], "confirmed", welcomed)
    _set_status(db, g3.id, 1, "confirmed")
    db.add(GroupReviewer(group_id=g3.id, user_id=moderator.id, granted_by=admin2.id))
    channel3 = db.execute(select(ChatChannel).where(ChatChannel.group_id == g3.id)).scalar_one()
    lines3 = [
        (1, "Congratulations everyone, the board is complete!"),
        (6, "Well done, team."),
        (11, "See you at Thursday's call."),
    ]
    for seq, (seat_index, body) in enumerate(lines3, start=1):
        db.add(
            ChatMessage(
                channel_id=channel3.id,
                seq=seq,
                sender_user_id=b3[seat_index].id,
                client_message_id=uuid.uuid4(),
                body=body,
            )
        )
    channel3.last_seq = len(lines3)

    # People waiting for a seat; Ada proposed seating Paul, waiting for a second administrator.
    waiting = [_user(db, u, n, e, "member", 300 + i) for i, (u, n, e) in enumerate(WAITING)]
    db.add(
        AssignmentProposal(
            group_id=g2.id,
            seat_index=6,
            action="assign",
            user_id=waiting[0].id,
            reason="Joined last week and completed onboarding",
            proposed_by=admin.id,
        )
    )

    # Someone who signed up but never used the confirmation link (try "Confirm account").
    _user(db, "nadia", "Nadia Fotso", "nadia@example.test", "member", 400, verified=False)

    # Moderation queue: a reported chat message and a reported member.
    spam = ChatMessage(
        channel_id=channel1.id,
        seq=channel1.last_seq + 1,
        sender_user_id=board1[14].id,
        client_message_id=uuid.uuid4(),
        body="Message me privately for a special offer!!!",
    )
    db.add(spam)
    channel1.last_seq += 1
    db.flush()
    db.add(
        Report(
            reporter_user_id=board1[8].id,
            target_type="message",
            target_message_id=spam.id,
            target_user_id=board1[14].id,
            category="spam",
            details="The same message was posted several times.",
        )
    )
    db.add(
        Report(
            reporter_user_id=board1[12].id,
            target_type="user",
            target_user_id=board1[11].id,
            category="harassment",
            details="Keeps messaging me after I asked him to stop.",
        )
    )

    # Support queue: one from a member, one from a visitor who couldn't sign up.
    db.add(
        SupportRequest(
            user_id=board1[5].id,
            category="account",
            subject="I changed my phone number",
            body="I have a new number. How do I update it, and will my board see it?",
        )
    )
    db.add(
        SupportRequest(
            contact_email="visitor@example.test",
            category="other",
            subject="My invitation link expired",
            body="A friend sent me a link yesterday but it says it has expired. What should I do?",
        )
    )

    # A pending account-closure request.
    db.add(
        AccountClosureRequest(user_id=board1[15].id, reason="Moving abroad and won't be active.")
    )

    # Prisca's invitation links in each state (none can be opened: only fingerprints are kept).
    for created, used_by, revoked in [
        (now - timedelta(hours=1), None, False),
        (now - timedelta(days=2), waiting[1], False),
        (now - timedelta(days=3), None, False),
        (now - timedelta(days=1), None, True),
    ]:
        db.add(
            Invitation(
                inviter_user_id=board1[9].id,
                token_hash=hash_token(new_token()[0]),
                created_at=created,
                expires_at=created + timedelta(hours=6),
                used_at=created + timedelta(hours=2) if used_by else None,
                used_by_user_id=used_by.id if used_by else None,
                revoked_at=created + timedelta(hours=1) if revoked else None,
            )
        )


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
