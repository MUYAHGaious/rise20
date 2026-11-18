"""Shared steps for API tests."""

import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Invitation, User
from app.security.tokens import new_token
from tests.conftest import Api

PASSWORD = "correct horse battery"
DEVICE_COOKIE = "__Host-rise20_device"


def founder(api: Api) -> uuid.UUID:
    """An active member who sends the invitations tests sign up with."""
    with Session(api.engine) as db:
        existing = db.execute(
            select(User.id).where(User.username == "test_founder")
        ).scalar_one_or_none()
        if existing is not None:
            return existing
        user = User(
            username="test_founder",
            display_name="Test Founder",
            email="founder@example.test",
            country="CM",
            password_hash="unusable",
            account_status="active",
            email_verified_at=datetime.now(UTC),
            current_level_id=1,
        )
        db.add(user)
        db.commit()
        return user.id


def new_invitation(api: Api, *, inviter: uuid.UUID | None = None, hours: int = 6) -> str:
    raw, token_hash = new_token()
    with Session(api.engine) as db:
        db.add(
            Invitation(
                inviter_user_id=inviter or founder(api),
                token_hash=token_hash,
                expires_at=datetime.now(UTC) + timedelta(hours=hours),
            )
        )
        db.commit()
    return raw


def new_phone() -> str:
    return f"69{secrets.randbelow(10_000_000):07d}"


def new_identity() -> dict[str, str]:
    tag = secrets.token_hex(4)
    return {
        "display_name": f"Test Member {tag}",
        "username": f"member_{tag}",
        "email": f"member.{tag}@example.test",
        "country": "CM",
        "phone": new_phone(),
        "password": PASSWORD,
    }


def fresh_device(api: Api) -> None:
    """Forget this browser's marker, as if the next request came from another device."""
    api.client.cookies.delete(DEVICE_COOKIE)


def register(api: Api, **overrides: Any) -> dict[str, str]:
    body = new_identity() | {"invitation_token": new_invitation(api)} | overrides
    fresh_device(api)
    response = api.client.post("/api/v1/auth/register", json=body)
    assert response.status_code == 202, response.text
    return body


def register_and_verify(api: Api, **overrides: Any) -> dict[str, str]:
    body = register(api, **overrides)
    token = api.link_token(body["email"])
    response = api.client.post("/api/v1/auth/verify-email", json={"token": token})
    assert response.status_code == 200, response.text
    return body


def sign_in(api: Api, identity: dict[str, str]) -> dict[str, Any]:
    response = api.client.post(
        "/api/v1/auth/login",
        json={"identifier": identity["email"], "password": identity["password"]},
    )
    assert response.status_code == 200, response.text
    return response.json()
