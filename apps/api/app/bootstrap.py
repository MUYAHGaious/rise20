"""Create the first super administrator on a fresh install.

Sign-up needs an invitation, and a new site has nobody to send one, so the owner's account is
made once from the server's command line:

    docker compose -p rise20 exec api python -m app.bootstrap

It asks for the details and the password (never taken as an argument, so it stays out of shell
history), and refuses to run once any super administrator exists.
"""

import getpass
import sys
from datetime import UTC, datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, sessionmaker

from app import audit
from app.db.models import ProfilePrivacy, User, UserContact
from app.db.session import get_engine
from app.security.passwords import hash_password, password_problem


class BootstrapError(Exception):
    """The first administrator could not be created; the message says why."""


def create_first_admin(
    db: Session, *, email: str, display_name: str, username: str, password: str, country: str = "CM"
) -> User:
    """Add a verified, active super administrator in the current transaction."""
    email = email.strip().lower()
    username = username.strip().lower()
    display_name = display_name.strip()
    if not email or "@" not in email or not username or not display_name:
        raise BootstrapError("Email, username and display name are all required.")
    exists = db.execute(
        select(func.count()).select_from(User).where(User.role == "super_administrator")
    ).scalar_one()
    if exists:
        raise BootstrapError(
            "A super administrator already exists. Invite new staff from the admin console."
        )
    taken = db.execute(
        select(User.id).where(or_(User.email == email, User.username == username))
    ).first()
    if taken is not None:
        raise BootstrapError("That email or username is already in use.")
    problem = password_problem(password, username=username, email=email)
    if problem:
        raise BootstrapError(problem)

    user = User(
        username=username,
        display_name=display_name,
        email=email,
        country=country,
        password_hash=hash_password(password),
        account_status="active",
        email_verified_at=datetime.now(UTC),
        role="super_administrator",
        current_level_id=1,
    )
    db.add(user)
    db.flush()
    db.add(UserContact(user_id=user.id))
    db.add(ProfilePrivacy(user_id=user.id))
    audit.record(
        db,
        actor=None,
        action="admin.bootstrap",
        target_type="user",
        target_id=user.id,
        reason="First super administrator created from the server command line",
    )
    return user


def main() -> None:
    email = input("Email: ")
    username = input("Username: ")
    display_name = input("Display name: ")
    country = (input("Country code [CM]: ").strip() or "CM").upper()
    password = getpass.getpass("Password (12+ characters): ")
    if password != getpass.getpass("Repeat password: "):
        sys.exit("The passwords don't match.")
    with sessionmaker(bind=get_engine(), expire_on_commit=False)() as db:
        try:
            user = create_first_admin(
                db,
                email=email,
                display_name=display_name,
                username=username,
                password=password,
                country=country,
            )
        except BootstrapError as exc:
            sys.exit(str(exc))
        db.commit()
    print(f"Created super administrator @{user.username}. Sign in at the site with {user.email}.")


if __name__ == "__main__":
    main()
