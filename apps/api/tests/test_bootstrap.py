"""Creating the first super administrator on a fresh install, where no invitation exists yet.

Each test works inside one transaction and rolls it back, so the shared test database is unchanged.
"""

import pytest
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.bootstrap import BootstrapError, create_first_admin
from app.db.models import AuditLog, User
from app.security.passwords import verify_password

pytestmark = pytest.mark.db

GOOD = "a long enough pass phrase 2026"


def _without_super_admins(db: Session) -> None:
    for u in db.execute(select(User).where(User.role == "super_administrator")).scalars():
        u.role = "member"
    db.flush()


def test_creates_a_verified_super_admin(app_engine: Engine) -> None:
    with Session(app_engine) as db:
        _without_super_admins(db)
        user = create_first_admin(
            db,
            email=" Owner@Example.test ",
            display_name="Site Owner",
            username="owner1",
            password=GOOD,
        )
        assert user.role == "super_administrator"
        assert user.account_status == "active"
        assert user.email == "owner@example.test"
        assert user.email_verified_at is not None
        assert verify_password(user.password_hash, GOOD)
        logged = db.execute(
            select(AuditLog).where(
                AuditLog.action == "admin.bootstrap", AuditLog.target_id == str(user.id)
            )
        ).scalar_one()
        assert logged.actor_user_id is None
        db.rollback()


def test_refuses_when_a_super_admin_already_exists(app_engine: Engine) -> None:
    with Session(app_engine) as db:
        _without_super_admins(db)
        create_first_admin(
            db,
            email="first@example.test",
            display_name="First Owner",
            username="first1",
            password=GOOD,
        )
        with pytest.raises(BootstrapError, match="already"):
            create_first_admin(
                db,
                email="second@example.test",
                display_name="Second Owner",
                username="second1",
                password=GOOD,
            )
        db.rollback()


def test_refuses_a_weak_password(app_engine: Engine) -> None:
    with Session(app_engine) as db:
        _without_super_admins(db)
        with pytest.raises(BootstrapError):
            create_first_admin(
                db,
                email="weak@example.test",
                display_name="Weak Pass",
                username="weak1",
                password="short",
            )
        db.rollback()


def test_refuses_an_email_or_username_already_taken(app_engine: Engine) -> None:
    with Session(app_engine) as db:
        _without_super_admins(db)
        create_first_admin(
            db,
            email="taken@example.test",
            display_name="Taken One",
            username="taken1",
            password=GOOD,
        )
        db.execute(select(User).where(User.username == "taken1")).scalar_one().role = "member"
        db.flush()
        with pytest.raises(BootstrapError, match="in use"):
            create_first_admin(
                db,
                email="taken@example.test",
                display_name="Taken Two",
                username="taken2",
                password=GOOD,
            )
        db.rollback()
