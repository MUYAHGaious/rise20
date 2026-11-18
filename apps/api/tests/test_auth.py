"""Accounts: registration, verification, sign-in, recovery and sessions (PRD §11, acceptance 1, 2)."""

import pytest

from app.security.sessions import COOKIE_NAME
from tests.conftest import Api
from tests.helpers import (
    PASSWORD,
    fresh_device,
    new_identity,
    new_invitation,
    register,
    register_and_verify,
    sign_in,
)

pytestmark = pytest.mark.db


def post_register(api: Api, body: dict[str, str]):
    fresh_device(api)
    return api.client.post(
        "/api/v1/auth/register", json={"invitation_token": new_invitation(api)} | body
    )


def test_register_sends_a_verification_link(api: Api) -> None:
    body = register(api)
    mail = api.outbox.outbox[-1]
    assert mail.to == body["email"]
    assert "/verify-email?token=" in mail.text


def test_unverified_account_cannot_sign_in(api: Api) -> None:
    body = register(api)
    response = api.client.post(
        "/api/v1/auth/login", json={"identifier": body["email"], "password": PASSWORD}
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "email_not_verified"


def test_verified_member_signs_in_by_email_or_username(api: Api) -> None:
    body = register_and_verify(api)
    signed = sign_in(api, body)
    assert signed["user"]["email"] == body["email"]
    assert signed["user"]["level"]["code"] == "GENESIS"
    assert COOKIE_NAME in api.client.cookies
    by_username = api.client.post(
        "/api/v1/auth/login", json={"identifier": body["username"].upper(), "password": PASSWORD}
    )
    assert by_username.status_code == 200
    me = api.client.get("/api/v1/me")
    assert me.status_code == 200
    assert me.json()["username"] == body["username"]


def test_session_cookie_is_locked_down(api: Api) -> None:
    body = register_and_verify(api)
    response = api.client.post(
        "/api/v1/auth/login", json={"identifier": body["email"], "password": PASSWORD}
    )
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "secure" in cookie
    assert "samesite=lax" in cookie
    assert "path=/" in cookie
    assert "domain=" not in cookie


def test_registering_an_existing_email_looks_the_same(api: Api) -> None:
    """No account enumeration: same status and message; the owner gets a notice instead."""
    first = register_and_verify(api)
    second = new_identity() | {"email": first["email"].upper()}
    response = post_register(api, second)
    assert response.status_code == 202
    assert response.json() == {
        "message": "Thanks. Check your email for a link to confirm your address."
    }
    assert "already has one" in api.outbox.outbox[-1].text


def test_wrong_password_and_unknown_account_give_the_same_answer(api: Api) -> None:
    body = register_and_verify(api)
    wrong = api.client.post(
        "/api/v1/auth/login", json={"identifier": body["email"], "password": "not the password"}
    )
    unknown = api.client.post(
        "/api/v1/auth/login", json={"identifier": "nobody@example.test", "password": "whatever"}
    )
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_weak_and_personal_passwords_are_refused(api: Api) -> None:
    body = new_identity()
    for password, expected in [
        ("short", "at least 12"),
        ("password1234", "too common"),
        (f"{body['username']}xyz123", "username"),
    ]:
        response = post_register(api, body | {"password": password})
        assert response.status_code == 422, password
        fields = {f["field"]: f["message"] for f in response.json()["error"]["fields"]}
        assert expected in fields["password"]


def test_taken_username_is_reported_on_the_field(api: Api) -> None:
    first = register(api)
    response = post_register(api, new_identity() | {"username": first["username"]})
    assert response.status_code == 422
    assert response.json()["error"]["fields"][0]["field"] == "username"


def test_invalid_phone_is_refused_and_valid_phone_is_stored_privately(api: Api) -> None:
    bad = post_register(api, new_identity() | {"phone": "12"})
    assert bad.status_code == 422
    body = register_and_verify(api, phone="6 90 00 01 23")
    me = sign_in(api, body)["user"]
    assert me["phone"] == "+237 6 90 00 01 23"


def test_verification_link_is_safe_to_open_twice(api: Api) -> None:
    body = register(api)
    token = api.link_token(body["email"])
    first = api.client.post("/api/v1/auth/verify-email", json={"token": token})
    again = api.client.post("/api/v1/auth/verify-email", json={"token": token})
    assert first.status_code == again.status_code == 200
    bogus = api.client.post("/api/v1/auth/verify-email", json={"token": "x" * 43})
    assert bogus.status_code == 400


def test_password_reset_is_single_use_and_signs_out_everywhere(api: Api) -> None:
    body = register_and_verify(api)
    sign_in(api, body)
    assert api.client.get("/api/v1/me").status_code == 200

    unknown = api.client.post("/api/v1/auth/forgot-password", json={"email": "nobody@example.test"})
    known = api.client.post("/api/v1/auth/forgot-password", json={"email": body["email"]})
    assert unknown.status_code == known.status_code == 202
    assert unknown.json() == known.json()

    token = api.link_token(body["email"])
    new = "a much better pass phrase"
    assert (
        api.client.post(
            "/api/v1/auth/reset-password", json={"token": token, "new_password": new}
        ).status_code
        == 200
    )
    reused = api.client.post(
        "/api/v1/auth/reset-password", json={"token": token, "new_password": "another good phrase"}
    )
    assert reused.status_code == 400
    assert api.client.get("/api/v1/me").status_code == 401  # old session revoked
    sign_in(api, body | {"password": new})


def test_sessions_can_be_listed_and_revoked(api: Api) -> None:
    body = register_and_verify(api)
    sign_in(api, body)
    first_cookie = api.client.cookies[COOKIE_NAME]
    sign_in(api, body)  # a second device
    sessions = api.client.get("/api/v1/auth/sessions").json()["items"]
    assert len(sessions) == 2
    assert sum(s["current"] for s in sessions) == 1

    assert api.client.post("/api/v1/auth/sessions/revoke-others").status_code == 204
    assert len(api.client.get("/api/v1/auth/sessions").json()["items"]) == 1

    api.client.cookies.clear()
    api.client.cookies.set(COOKIE_NAME, first_cookie)
    assert api.client.get("/api/v1/me").status_code == 401


def test_logout_ends_the_session(api: Api) -> None:
    sign_in(api, register_and_verify(api))
    assert api.client.post("/api/v1/auth/logout").status_code == 204
    assert api.client.get("/api/v1/me").status_code == 401


def test_cross_site_writes_are_blocked(api: Api) -> None:
    sign_in(api, register_and_verify(api))
    response = api.client.post("/api/v1/auth/logout", headers={"Origin": "https://evil.example"})
    assert response.status_code == 403
    assert api.client.get("/api/v1/me").status_code == 200


def test_repeated_failed_sign_ins_are_rate_limited(api: Api) -> None:
    body = register_and_verify(api)
    codes = [
        api.client.post(
            "/api/v1/auth/login", json={"identifier": body["email"], "password": "wrong guess"}
        ).status_code
        for _ in range(11)
    ]
    assert codes[:10] == [401] * 10
    assert codes[10] == 429


def test_errors_use_one_shape(api: Api) -> None:
    response = post_register(api, {"email": "not-an-email"})
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_failed"
    assert {f["field"] for f in error["fields"]} >= {"display_name", "username", "password"}


def test_signing_up_again_before_confirming_replaces_the_first_attempt(api: Api) -> None:
    """Pre-hijacking: a stranger registers someone's address first; the real owner registers too."""
    stranger = register(api, password="stranger pass phrase")
    stale_token = api.link_token(stranger["email"])
    owner = new_identity() | {"email": stranger["email"], "password": "owner pass phrase 1"}
    assert post_register(api, owner).status_code == 202
    assert (
        api.client.post("/api/v1/auth/verify-email", json={"token": stale_token}).status_code == 400
    )
    fresh = api.link_token(owner["email"])
    assert api.client.post("/api/v1/auth/verify-email", json={"token": fresh}).status_code == 200
    stranger_try = api.client.post(
        "/api/v1/auth/login",
        json={"identifier": owner["email"], "password": "stranger pass phrase"},
    )
    assert stranger_try.status_code == 401
    sign_in(api, owner)


def test_changing_the_password_kills_outstanding_reset_links(api: Api) -> None:
    body = register_and_verify(api)
    api.client.post("/api/v1/auth/forgot-password", json={"email": body["email"]})
    token = api.link_token(body["email"])
    sign_in(api, body)
    changed = api.client.post(
        "/api/v1/auth/change-password",
        json={"current_password": PASSWORD, "new_password": "a fresh pass phrase"},
    )
    assert changed.status_code == 204
    reset = api.client.post(
        "/api/v1/auth/reset-password", json={"token": token, "new_password": "attacker pass phrase"}
    )
    assert reset.status_code == 400


def test_reset_confirms_an_unconfirmed_address(api: Api) -> None:
    body = register(api)
    api.client.post("/api/v1/auth/forgot-password", json={"email": body["email"]})
    token = api.link_token(body["email"])
    assert (
        api.client.post(
            "/api/v1/auth/reset-password",
            json={"token": token, "new_password": "brand new phrase 9"},
        ).status_code
        == 200
    )
    sign_in(api, body | {"password": "brand new phrase 9"})


def test_display_names_cannot_carry_links_or_line_breaks(api: Api) -> None:
    for name in ["Visit https://evil.example", "Line\nbreak", "<b>bold</b>"]:
        response = post_register(api, new_identity() | {"display_name": name})
        assert response.status_code == 422, name


def test_verification_email_carries_no_member_typed_text(api: Api) -> None:
    register(api, display_name="Totally Legit Bank")
    assert "Totally Legit Bank" not in api.outbox.outbox[-1].text


def test_forwarded_address_is_ignored_from_untrusted_peers() -> None:
    from app.config import get_settings
    from app.security.ratelimit import client_ip

    get_settings().trusted_proxies = ["127.0.0.1"]
    assert client_ip("6.6.6.6", "203.0.113.9") == "203.0.113.9"
    assert client_ip("203.0.113.9, 127.0.0.1", "127.0.0.1") == "203.0.113.9"
    assert client_ip("1.2.3.4, 203.0.113.9", "127.0.0.1") == "203.0.113.9"


# ---------------------------------------------------------------- invitation-only, one per phone, one per device


def test_sign_up_needs_a_valid_invitation(api: Api) -> None:
    fresh_device(api)
    missing = api.client.post("/api/v1/auth/register", json=new_identity())
    assert missing.status_code == 403
    assert missing.json()["error"]["code"] == "invitation_required"
    expired = api.client.post(
        "/api/v1/auth/register",
        json=new_identity() | {"invitation_token": new_invitation(api, hours=-1)},
    )
    assert expired.json()["error"]["code"] == "invitation_required"


def test_an_invitation_works_only_once(api: Api) -> None:
    token = new_invitation(api)
    assert post_register(api, new_identity() | {"invitation_token": token}).status_code == 202
    fresh_device(api)
    again = api.client.post(
        "/api/v1/auth/register", json=new_identity() | {"invitation_token": token}
    )
    assert again.json()["error"]["code"] == "invitation_required"


def test_one_account_per_phone_number(api: Api) -> None:
    first = register_and_verify(api)
    same_phone = post_register(api, new_identity() | {"phone": "+237" + first["phone"]})
    assert same_phone.status_code == 422
    assert (
        same_phone.json()["error"]["fields"][0]["message"]
        == "This phone number is already used by another account."
    )


def test_one_account_per_device(api: Api) -> None:
    body = new_identity() | {"invitation_token": new_invitation(api)}
    fresh_device(api)
    assert api.client.post("/api/v1/auth/register", json=body).status_code == 202
    marker = api.client.cookies.get("__Host-rise20_device")
    assert marker
    api.client.post("/api/v1/auth/verify-email", json={"token": api.link_token(body["email"])})

    second = api.client.post(
        "/api/v1/auth/register", json=new_identity() | {"invitation_token": new_invitation(api)}
    )
    assert second.status_code == 403
    assert second.json()["error"]["code"] == "device_has_account"

    # Clearing cookies doesn't help: the page also sends the marker it kept in local storage.
    api.client.cookies.clear()
    third = api.client.post(
        "/api/v1/auth/register",
        json=new_identity() | {"invitation_token": new_invitation(api)},
        headers={"X-Rise20-Device": marker},
    )
    assert third.json()["error"]["code"] == "device_has_account"


def test_two_unconfirmed_sign_ups_on_one_device_cannot_both_be_confirmed(api: Api) -> None:
    fresh_device(api)
    first = new_identity() | {"invitation_token": new_invitation(api)}
    second = new_identity() | {"invitation_token": new_invitation(api)}
    assert api.client.post("/api/v1/auth/register", json=first).status_code == 202
    assert api.client.post("/api/v1/auth/register", json=second).status_code == 202

    ok = api.client.post(
        "/api/v1/auth/verify-email", json={"token": api.link_token(first["email"])}
    )
    assert ok.status_code == 200
    refused = api.client.post(
        "/api/v1/auth/verify-email", json={"token": api.link_token(second["email"])}
    )
    assert refused.status_code == 403
    assert refused.json()["error"]["code"] == "device_has_account"


def test_sign_in_from_a_new_device_raises_an_alert(api: Api) -> None:
    body = register_and_verify(api)
    sign_in(api, body)
    sign_in(api, body)  # same browser: no alert
    fresh_device(api)
    sign_in(api, body)  # unfamiliar browser
    events = [n["event_type"] for n in api.client.get("/api/v1/notifications").json()["items"]]
    assert events.count("security.new_sign_in") == 1


def test_an_expired_unconfirmed_sign_up_releases_its_phone_number(api: Api) -> None:
    from sqlalchemy import update
    from sqlalchemy.orm import Session

    from app.db.models import AuthToken, User

    squatter = register(api)  # never confirmed
    blocked = post_register(api, new_identity() | {"phone": squatter["phone"]})
    assert blocked.status_code == 422  # its confirmation link is still live

    with Session(api.engine) as db:
        user_id = db.query(User.id).filter(User.email == squatter["email"]).scalar()
        db.execute(
            update(AuthToken)
            .where(AuthToken.user_id == user_id)
            .values(expires_at=AuthToken.created_at)
        )
        db.commit()
    owner = register_and_verify(api, phone=squatter["phone"])
    sign_in(api, owner)
