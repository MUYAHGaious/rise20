"""Board chat, blocks, reports, notifications, invitations and the directory (PRD §5, §12-§14; acceptance 8, 9)."""

import uuid
from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import EmailDelivery, User
from app.mail.sender import MemoryMailer
from app.modules.board.service import apply_assignment, create_group
from app.modules.notifications.service import process_email_queue
from tests.conftest import Api
from tests.helpers import new_identity, register_and_verify, sign_in

pytestmark = pytest.mark.db


@pytest.fixture
def db(app_engine: Engine) -> Iterator[Session]:
    with sessionmaker(bind=app_engine, expire_on_commit=False)() as session:
        yield session


def uid(db: Session, email: str) -> uuid.UUID:
    return db.execute(select(User.id).where(User.email == email)).scalar_one()


def seat_all(db: Session, emails: list[str]) -> uuid.UUID:
    group = create_group(
        db, name=f"Board {uuid.uuid4().hex[:4]}", level_code="GENESIS", actor=None, reason="test"
    )
    for index, email in enumerate(emails, start=1):
        apply_assignment(
            db,
            group_id=group.id,
            seat_index=index,
            user_id=uid(db, email),
            actor=None,
            approver=None,
            reason="test",
        )
    db.commit()
    return group.id


def test_board_chat_is_private_to_its_board(api: Api, db: Session) -> None:
    a, b, outsider = register_and_verify(api), register_and_verify(api), register_and_verify(api)
    seat_all(db, [a["email"], b["email"]])
    seat_all(db, [outsider["email"]])

    sign_in(api, a)
    channel = api.client.get("/api/v1/channels").json()["items"][0]
    sent = api.client.post(
        f"/api/v1/channels/{channel['id']}/messages",
        json={"client_message_id": str(uuid.uuid4()), "body": "Hello board"},
    )
    assert sent.status_code == 201
    assert sent.json()["seq"] == 1

    sign_in(api, outsider)
    assert api.client.get(f"/api/v1/channels/{channel['id']}/messages").status_code == 404
    blocked = api.client.post(
        f"/api/v1/channels/{channel['id']}/messages",
        json={"client_message_id": str(uuid.uuid4()), "body": "hi"},
    )
    assert blocked.status_code == 404

    sign_in(api, b)
    mine = api.client.get("/api/v1/channels").json()["items"][0]
    assert mine["unread"] == 1
    page = api.client.get(f"/api/v1/channels/{channel['id']}/messages").json()
    assert [m["body"] for m in page["items"]] == ["Hello board"]
    assert page["items"][0]["client_message_id"] is None  # only echoed to the sender
    api.client.post(f"/api/v1/channels/{channel['id']}/read", json={"last_read_seq": 1})
    assert api.client.get("/api/v1/channels").json()["items"][0]["unread"] == 0


def test_retried_send_does_not_duplicate(api: Api, db: Session) -> None:
    a = register_and_verify(api)
    seat_all(db, [a["email"]])
    sign_in(api, a)
    channel = api.client.get("/api/v1/channels").json()["items"][0]["id"]
    client_id = str(uuid.uuid4())
    first = api.client.post(
        f"/api/v1/channels/{channel}/messages",
        json={"client_message_id": client_id, "body": "once"},
    )
    retry = api.client.post(
        f"/api/v1/channels/{channel}/messages",
        json={"client_message_id": client_id, "body": "once"},
    )
    assert first.json()["id"] == retry.json()["id"]
    assert len(api.client.get(f"/api/v1/channels/{channel}/messages").json()["items"]) == 1


def test_catch_up_after_reconnecting(api: Api, db: Session) -> None:
    a = register_and_verify(api)
    seat_all(db, [a["email"]])
    sign_in(api, a)
    channel = api.client.get("/api/v1/channels").json()["items"][0]["id"]
    for text in ["one", "two", "three"]:
        api.client.post(
            f"/api/v1/channels/{channel}/messages",
            json={"client_message_id": str(uuid.uuid4()), "body": text},
        )
    missed = api.client.get(f"/api/v1/channels/{channel}/messages", params={"after_seq": 1}).json()[
        "items"
    ]
    assert [m["body"] for m in missed] == ["two", "three"]
    older = api.client.get(
        f"/api/v1/channels/{channel}/messages", params={"before_seq": 3, "limit": 1}
    ).json()
    assert [m["body"] for m in older["items"]] == ["two"]
    assert older["has_more"] is True


def test_edit_delete_block_and_report(api: Api, db: Session) -> None:
    a, b = register_and_verify(api), register_and_verify(api)
    seat_all(db, [a["email"], b["email"]])
    sign_in(api, a)
    channel = api.client.get("/api/v1/channels").json()["items"][0]["id"]
    msg = api.client.post(
        f"/api/v1/channels/{channel}/messages",
        json={"client_message_id": str(uuid.uuid4()), "body": "typo"},
    ).json()
    edited = api.client.patch(f"/api/v1/messages/{msg['id']}", json={"body": "fixed"}).json()
    assert edited["body"] == "fixed"
    assert edited["edited_at"] is not None

    sign_in(api, b)
    assert (
        api.client.patch(f"/api/v1/messages/{msg['id']}", json={"body": "hijack"}).status_code
        == 403
    )
    report = api.client.post(f"/api/v1/messages/{msg['id']}/report", json={"category": "spam"})
    assert report.status_code == 201
    assert (
        api.client.post("/api/v1/blocks", json={"member_id": str(uid(db, a["email"]))}).status_code
        == 204
    )
    assert api.client.get(f"/api/v1/channels/{channel}/messages").json()["items"] == []

    sign_in(api, a)
    assert api.client.delete(f"/api/v1/messages/{msg['id']}").status_code == 204
    gone = api.client.get(f"/api/v1/channels/{channel}/messages").json()["items"][0]
    assert gone["body"] is None
    assert gone["state"] == "deleted"


def test_invitation_create_copy_revoke(api: Api) -> None:
    member = register_and_verify(api)
    sign_in(api, member)
    created = api.client.post("/api/v1/invitations")
    assert created.status_code == 201
    link = created.json()["url"]
    token = link.split("token=", 1)[1]
    assert api.client.get(f"/api/v1/invitations/check/{token}").json()["valid"] is True
    listed = api.client.get("/api/v1/invitations").json()["items"]
    assert listed[0]["status"] == "active"
    revoked = api.client.post(f"/api/v1/invitations/{listed[0]['id']}/revoke").json()
    assert revoked["status"] == "revoked"
    assert api.client.get(f"/api/v1/invitations/check/{token}").json()["valid"] is False


def test_invitation_records_who_invited_and_tells_them(api: Api) -> None:
    inviter = register_and_verify(api)
    sign_in(api, inviter)
    token = api.client.post("/api/v1/invitations").json()["url"].split("token=", 1)[1]
    api.client.cookies.clear()
    from tests.helpers import fresh_device

    fresh_device(api)
    joined = api.client.post(
        "/api/v1/auth/register", json=new_identity() | {"invitation_token": token}
    )
    assert joined.status_code == 202
    sign_in(api, inviter)
    assert api.client.get("/api/v1/invitations").json()["items"][0]["status"] == "used"
    events = [n["event_type"] for n in api.client.get("/api/v1/notifications").json()["items"]]
    assert "invitation.used" in events


def test_directory_lists_only_members_who_opted_in(api: Api) -> None:
    listed = register_and_verify(api, display_name="Listed Person")
    hidden = register_and_verify(api, display_name="Hidden Person")
    sign_in(api, listed)
    api.client.patch("/api/v1/me/privacy", json={"directory_listed": True})
    found = api.client.get("/api/v1/directory", params={"q": "person"}).json()["items"]
    names = {f["display_name"] for f in found}
    assert "Listed Person" in names
    assert "Hidden Person" not in names
    assert hidden


def test_notifications_read_and_email_queue(api: Api, db: Session) -> None:
    member = register_and_verify(api)
    seat_all(db, [member["email"]])  # sends "group.assigned", in-app and by email
    sign_in(api, member)
    page = api.client.get("/api/v1/notifications").json()
    assert page["unread_count"] >= 1
    first = page["items"][0]
    assert first["title"] == "You have a new position"
    assert api.client.patch(f"/api/v1/notifications/{first['id']}/read").json()["read"] is True
    api.client.post("/api/v1/notifications/read-all")
    assert api.client.get("/api/v1/notifications").json()["unread_count"] == 0

    mailer = MemoryMailer()
    process_email_queue(db, mailer)
    assert any(m.to == member["email"] and "new position" in m.subject for m in mailer.outbox)
    sent = (
        db.execute(
            select(EmailDelivery.status).where(EmailDelivery.user_id == uid(db, member["email"]))
        )
        .scalars()
        .all()
    )
    assert "sent" in sent


def test_support_request_from_a_visitor_needs_an_email(api: Api) -> None:
    body = {
        "category": "account",
        "subject": "Can't sign up",
        "body": "My device was refused at sign-up.",
    }
    assert api.client.post("/api/v1/support/requests", json=body).status_code == 422
    ok = api.client.post(
        "/api/v1/support/requests", json=body | {"contact_email": "visitor@example.test"}
    )
    assert ok.status_code == 201
    assert ok.json()["status"] == "open"


def test_labels_are_public(api: Api) -> None:
    labels = api.client.get("/api/v1/config/labels").json()
    assert labels["roles"]["legend"] == "Legend"
    assert labels["levels"]["APEX"] == "APEX"
