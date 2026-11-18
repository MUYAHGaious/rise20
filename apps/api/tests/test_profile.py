"""Profile, contact sharing and preferences (PRD §7.2, §11, §19; acceptance 12)."""

import pytest
from sqlalchemy import Engine, text

from tests.conftest import Api
from tests.helpers import register_and_verify, sign_in

pytestmark = pytest.mark.db


def test_everything_is_private_by_default(api: Api) -> None:
    sign_in(api, register_and_verify(api))
    privacy = api.client.get("/api/v1/me/privacy").json()
    assert privacy == {
        "phone": "private",
        "whatsapp": "private",
        "email": "private",
        "country": "private",
        "directory_listed": False,
    }


def test_sharing_changes_are_recorded_and_can_be_revoked(api: Api) -> None:
    sign_in(api, register_and_verify(api))
    shared = api.client.patch(
        "/api/v1/me/privacy", json={"whatsapp": "group", "directory_listed": True}
    )
    assert shared.json()["whatsapp"] == "group"
    revoked = api.client.patch("/api/v1/me/privacy", json={"whatsapp": "private"})
    assert revoked.json()["whatsapp"] == "private"
    history = api.client.get("/api/v1/me/privacy/history").json()["items"]
    assert [(h["field"], h["new_value"]) for h in history][:3] == [
        ("whatsapp", "private"),
        ("directory", "true"),
        ("whatsapp", "group"),
    ] or {(h["field"], h["new_value"]) for h in history} == {
        ("whatsapp", "private"),
        ("directory", "true"),
        ("whatsapp", "group"),
    }


def test_profile_edits_and_phone_removal(api: Api) -> None:
    sign_in(api, register_and_verify(api))
    updated = api.client.patch(
        "/api/v1/me", json={"display_name": "Marie Dupont", "whatsapp": "+237 690000124"}
    )
    assert updated.status_code == 200
    me = updated.json()
    assert me["initials"] == "MD"
    assert me["whatsapp"] == "+237 6 90 00 01 24"
    cleared = api.client.patch("/api/v1/me", json={"whatsapp": None}).json()
    assert cleared["whatsapp"] is None
    bad = api.client.patch("/api/v1/me", json={"phone": "123"})
    assert bad.status_code == 422


def test_contact_numbers_are_encrypted_at_rest(api: Api, app_engine: Engine) -> None:
    body = register_and_verify(api, phone="690000125")
    sign_in(api, body)
    with app_engine.connect() as conn:
        blob = conn.execute(
            text(
                "SELECT c.phone_ciphertext FROM user_contact c JOIN users u ON u.id = c.user_id WHERE u.email = :e"
            ),
            {"e": body["email"]},
        ).scalar_one()
    assert b"690000125" not in bytes(blob)
    assert b"237" not in bytes(blob)


def test_security_notices_cannot_be_switched_off(api: Api) -> None:
    sign_in(api, register_and_verify(api))
    result = api.client.patch(
        "/api/v1/me/notification-preferences",
        json={
            "items": [
                {"event_type": "security.new_sign_in", "email_enabled": False},
                {"event_type": "announcement", "email_enabled": False},
            ]
        },
    ).json()["items"]
    by_type = {i["event_type"]: i for i in result}
    assert by_type["security.new_sign_in"]["email_enabled"] is True
    assert by_type["security.new_sign_in"]["can_disable"] is False
    assert by_type["announcement"]["email_enabled"] is False


def test_closure_can_be_requested_once(api: Api) -> None:
    sign_in(api, register_and_verify(api))
    first = api.client.post("/api/v1/me/closure-request", json={"reason": "Moving on"})
    assert first.status_code == 202
    assert first.json()["status"] == "pending"
    assert api.client.post("/api/v1/me/closure-request", json={}).status_code == 409


def test_signed_out_visitors_get_401(api: Api) -> None:
    assert api.client.get("/api/v1/me").status_code == 401
    assert api.client.get("/api/v1/me/privacy").status_code == 401
