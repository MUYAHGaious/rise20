"""Administration console (PRD §16; acceptance 11)."""

import uuid
from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, select, update
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import User
from tests.conftest import Api
from tests.helpers import (
    fresh_device,
    new_identity,
    new_invitation,
    register,
    register_and_verify,
    sign_in,
)

pytestmark = pytest.mark.db


@pytest.fixture
def db(app_engine: Engine) -> Iterator[Session]:
    with sessionmaker(bind=app_engine, expire_on_commit=False)() as session:
        yield session


def uid(db: Session, email: str) -> uuid.UUID:
    return db.execute(select(User.id).where(User.email == email)).scalar_one()


def make(api: Api, db: Session, role: str) -> dict[str, str]:
    body = register_and_verify(api)
    db.execute(update(User).where(User.email == body["email"]).values(role=role))
    db.commit()
    return body


def test_members_cannot_reach_admin(api: Api, db: Session) -> None:
    sign_in(api, register_and_verify(api))
    assert api.client.get("/api/v1/admin/overview").status_code == 403
    sign_in(api, make(api, db, "moderator"))
    assert api.client.get("/api/v1/admin/overview").status_code == 200
    assert api.client.get("/api/v1/admin/groups").status_code == 403  # administrators only


def test_seat_changes_need_a_second_administrator(api: Api, db: Session) -> None:
    first, second = make(api, db, "administrator"), make(api, db, "administrator")
    member = register_and_verify(api)

    sign_in(api, first)
    board = api.client.post(
        "/api/v1/admin/groups",
        json={"name": "GENESIS Board Test", "level_code": "GENESIS", "reason": "New board"},
    ).json()
    proposal = api.client.post(
        "/api/v1/admin/assignment-proposals",
        json={
            "group_id": board["id"],
            "seat_index": 8,
            "action": "assign",
            "member_id": str(uid(db, member["email"])),
            "reason": "Onboarding",
        },
    ).json()
    assert proposal["status"] == "pending"
    own = api.client.post(
        f"/api/v1/admin/assignment-proposals/{proposal['id']}/decision",
        json={"decision": "approve"},
    )
    assert own.status_code == 403

    sign_in(api, second)
    approved = api.client.post(
        f"/api/v1/admin/assignment-proposals/{proposal['id']}/decision",
        json={"decision": "approve"},
    ).json()
    assert approved["status"] == "applied"
    assert approved["reviewed_by"]["display_name"] == second["display_name"]

    sign_in(api, member)
    assert api.client.get("/api/v1/groups/current").json()["my_seat_index"] == 8

    sign_in(api, second)
    entries = api.client.get("/api/v1/admin/audit-logs", params={"action": "seat.assign"}).json()[
        "items"
    ]
    assert entries[0]["approver"]["display_name"] == second["display_name"]
    assert api.client.get("/api/v1/admin/audit-logs/verify").json()["intact"] is True


def test_suspend_level_and_role_changes(api: Api, db: Session) -> None:
    admin, member = make(api, db, "administrator"), register_and_verify(api)
    member_id = uid(db, member["email"])
    sign_in(api, admin)
    level = api.client.post(
        f"/api/v1/admin/members/{member_id}/level",
        json={"level_code": "IGNITE", "reason": "Completed onboarding"},
    )
    assert level.json()["level"]["code"] == "IGNITE"
    suspended = api.client.post(
        f"/api/v1/admin/members/{member_id}/status", json={"status": "suspended", "reason": "Spam"}
    )
    assert suspended.json()["account_status"] == "suspended"
    assert (
        api.client.post(
            f"/api/v1/admin/members/{member_id}/role", json={"role": "moderator", "reason": "x" * 5}
        ).status_code
        == 403
    )

    fresh_device(api)
    blocked = api.client.post(
        "/api/v1/auth/login", json={"identifier": member["email"], "password": member["password"]}
    )
    assert blocked.status_code == 403


def test_sign_up_settings_and_device_appeal(api: Api, db: Session) -> None:
    admin = make(api, db, "administrator")
    member = register_and_verify(api)  # this browser now holds member's marker
    marker = api.client.cookies.get("__Host-rise20_device")

    family = new_identity() | {"invitation_token": new_invitation(api)}
    refused = api.client.post(
        "/api/v1/auth/register", json=family, headers={"X-Rise20-Device": marker or ""}
    )
    assert refused.json()["error"]["code"] == "device_has_account"

    sign_in(api, admin)
    released = api.client.post(
        f"/api/v1/admin/members/{uid(db, member['email'])}/release-device",
        json={"reason": "Shared family phone"},
    )
    assert released.status_code == 200
    api.client.cookies.clear()
    allowed = api.client.post(
        "/api/v1/auth/register",
        json=family | {"invitation_token": new_invitation(api)},
        headers={"X-Rise20-Device": marker or ""},
    )
    assert allowed.status_code == 202

    sign_in(api, admin)
    off = api.client.put(
        "/api/v1/admin/config/registration.invitation_only",
        json={"value": False, "reason": "Open sign-up week"},
    )
    assert off.json()["value"] is False
    bad = api.client.put(
        "/api/v1/admin/config/registration.invitation_only", json={"value": "yes", "reason": "typo"}
    )
    assert bad.status_code == 422
    api.client.put(
        "/api/v1/admin/config/registration.invitation_only",
        json={"value": True, "reason": "Back to invitation-only"},
    )


def test_moderation_and_reports(api: Api, db: Session) -> None:
    moderator, member, reporter = (
        make(api, db, "moderator"),
        register_and_verify(api),
        register_and_verify(api),
    )
    sign_in(api, reporter)
    report = api.client.post(
        "/api/v1/reports",
        json={
            "target_type": "user",
            "target_id": str(uid(db, member["email"])),
            "category": "harassment",
        },
    ).json()

    sign_in(api, moderator)
    queue = api.client.get("/api/v1/admin/reports", params={"status": "open"}).json()["items"]
    row = next(r for r in queue if r["id"] == report["id"])
    assert row["target_message_id"] is None  # a report about a person, not a message
    restrict = api.client.post(
        "/api/v1/admin/moderation-actions",
        json={
            "action": "restrict_chat",
            "target_member_id": str(uid(db, member["email"])),
            "report_id": report["id"],
            "reason": "Abusive messages",
        },
    )
    assert restrict.status_code == 201
    suspend = api.client.post(
        "/api/v1/admin/moderation-actions",
        json={
            "action": "suspend",
            "target_member_id": str(uid(db, member["email"])),
            "reason": "Repeated abuse",
        },
    )
    assert suspend.status_code == 403  # moderators can't suspend
    resolved = api.client.post(
        f"/api/v1/admin/reports/{report['id']}/resolve",
        json={"outcome": "actioned", "note": "Chat paused"},
    ).json()
    assert resolved["status"] == "actioned"


def test_announcement_reaches_members(api: Api, db: Session) -> None:
    admin, member = make(api, db, "administrator"), register_and_verify(api)
    sign_in(api, admin)
    created = api.client.post(
        "/api/v1/admin/announcements",
        json={"title": "Community call", "body": "Thursday at 18:00.", "send_email": True},
    ).json()
    deliveries = api.client.get(f"/api/v1/admin/announcements/{created['id']}/deliveries").json()
    assert deliveries["counts"]["queued"] >= 1
    sign_in(api, member)
    assert api.client.get("/api/v1/announcements").json()["items"][0]["title"] == "Community call"


def test_closing_an_account_removes_personal_details(api: Api, db: Session) -> None:
    admin, member = make(api, db, "administrator"), register_and_verify(api)
    sign_in(api, member)
    request = api.client.post("/api/v1/me/closure-request", json={"reason": "Leaving"}).json()
    sign_in(api, admin)
    done = api.client.post(
        f"/api/v1/admin/closure-requests/{request['id']}/decision",
        json={"decision": "complete", "note": "Requested by member"},
    )
    assert done.json()["status"] == "completed"
    detail = api.client.get(f"/api/v1/admin/members/{done.json()['member']['member_id']}").json()
    assert detail["account_status"] == "closed"
    assert detail["display_name"] == "Former member"
    assert member["email"] not in detail["email"]
    fresh_device(api)
    gone = api.client.post(
        "/api/v1/auth/login", json={"identifier": member["email"], "password": member["password"]}
    )
    assert gone.status_code == 401


def test_reorganisation_demo_is_illustration_only(api: Api, db: Session) -> None:
    sign_in(api, make(api, db, "administrator"))
    demo = api.client.get("/api/v1/admin/reorganisation-demo").json()
    assert demo["left_board"][0]["label"] == "Demo member 2"  # left Guide shown as the new Legend
    assert demo["left_board"][3]["label"] == "Demo member 8"
    assert demo["left_board"][7]["label"] == "Open position"
    assert "Nothing here moves anyone automatically" in demo["note"]


def test_staff_cannot_act_on_equal_or_higher_accounts(api: Api, db: Session) -> None:
    moderator, other_mod = make(api, db, "moderator"), make(api, db, "moderator")
    admin, other_admin = make(api, db, "administrator"), make(api, db, "administrator")
    sign_in(api, moderator)
    peer = api.client.post(
        "/api/v1/admin/moderation-actions",
        json={
            "action": "warn",
            "target_member_id": str(uid(db, other_mod["email"])),
            "reason": "Testing rank",
        },
    )
    assert peer.status_code == 403
    sign_in(api, admin)
    same = api.client.post(
        f"/api/v1/admin/members/{uid(db, other_admin['email'])}/status",
        json={"status": "suspended", "reason": "Testing rank"},
    )
    assert same.status_code == 403
    via_moderation = api.client.post(
        "/api/v1/admin/moderation-actions",
        json={
            "action": "suspend",
            "target_member_id": str(uid(db, other_admin["email"])),
            "reason": "Testing rank",
        },
    )
    assert via_moderation.status_code == 403
    below = api.client.post(
        f"/api/v1/admin/members/{uid(db, moderator['email'])}/status",
        json={"status": "suspended", "reason": "Testing rank"},
    )
    assert below.status_code == 200


def test_admin_confirms_an_account_without_the_email_link(api: Api, db: Session) -> None:
    member = register(api)  # never clicks the link
    link = api.link_token(member["email"])
    member_id = uid(db, member["email"])

    sign_in(api, make(api, db, "moderator"))
    path = f"/api/v1/admin/members/{member_id}/confirm-account"
    assert api.client.post(path, json={"reason": "Checked by phone"}).status_code == 403

    sign_in(api, make(api, db, "administrator"))
    confirmed = api.client.post(path, json={"reason": "Checked by phone"})
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["account_status"] == "active"
    assert confirmed.json()["email_verified"] is True
    again = api.client.post(path, json={"reason": "Twice"})
    assert again.status_code == 409

    entries = api.client.get(
        "/api/v1/admin/audit-logs", params={"action": "member.confirm_account"}
    ).json()["items"]
    assert entries
    assert entries[0]["reason"] == "Checked by phone"

    # The member can sign in now, and the unused email link no longer works.
    sign_in(api, member)
    stale = api.client.post("/api/v1/auth/verify-email", json={"token": link})
    assert stale.json()["message"].startswith("Your email is confirmed")  # harmless, not an error


def test_admin_confirmation_keeps_the_one_account_per_device_rule(api: Api, db: Session) -> None:
    fresh_device(api)
    first = new_identity() | {"invitation_token": new_invitation(api)}
    second = new_identity() | {"invitation_token": new_invitation(api)}
    assert api.client.post("/api/v1/auth/register", json=first).status_code == 202
    assert api.client.post("/api/v1/auth/register", json=second).status_code == 202
    api.client.post("/api/v1/auth/verify-email", json={"token": api.link_token(first["email"])})

    sign_in(api, make(api, db, "administrator"))
    refused = api.client.post(
        f"/api/v1/admin/members/{uid(db, second['email'])}/confirm-account",
        json={"reason": "Asked by support"},
    )
    assert refused.status_code == 403
    assert refused.json()["error"]["code"] == "device_has_account"
