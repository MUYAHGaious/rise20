"""Boards, member cards, reviews and the dashboard (PRD §7-§9, §15; acceptance 3-7)."""

import uuid
from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, select, update
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import GroupReviewer, User
from app.modules.board.service import apply_assignment, create_group
from tests.conftest import Api
from tests.helpers import register_and_verify, sign_in

pytestmark = pytest.mark.db


@pytest.fixture
def db(app_engine: Engine) -> Iterator[Session]:
    with sessionmaker(bind=app_engine, expire_on_commit=False)() as session:
        yield session


def user_id(db: Session, email: str) -> uuid.UUID:
    return db.execute(select(User.id).where(User.email == email)).scalar_one()


def make_board(db: Session, seats: dict[int, str]) -> uuid.UUID:
    """A board with the given members seated, by seat index → email."""
    group = create_group(
        db,
        name=f"GENESIS Board {uuid.uuid4().hex[:4]}",
        level_code="GENESIS",
        actor=None,
        reason="test",
    )
    for index, email in seats.items():
        apply_assignment(
            db,
            group_id=group.id,
            seat_index=index,
            user_id=user_id(db, email),
            actor=None,
            approver=None,
            reason="test",
        )
    db.commit()
    return group.id


def test_member_without_a_seat_is_told_so(api: Api) -> None:
    sign_in(api, register_and_verify(api))
    response = api.client.get("/api/v1/groups/current")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "no_board"


def test_seated_member_sees_fifteen_seats_with_their_own_marked(api: Api, db: Session) -> None:
    legend = register_and_verify(api, display_name="Esther Mbah")
    me = register_and_verify(api, display_name="Prisca Manga")
    make_board(db, {1: legend["email"], 9: me["email"]})
    sign_in(api, me)
    board = api.client.get("/api/v1/groups/current").json()
    assert len(board["seats"]) == 15
    assert board["my_seat_index"] == 9
    assert board["seats"][0]["occupant"]["initials"] == "EM"
    assert board["seats"][0]["role"] == "legend"
    assert board["seats"][8]["status"] == "pending"
    assert board["seats"][1]["occupant"] is None
    assert board["seats"][1]["accessible_label"].endswith("Open position")


def test_other_boards_are_invisible(api: Api, db: Session) -> None:
    a = register_and_verify(api)
    b = register_and_verify(api)
    make_board(db, {1: a["email"]})
    other = make_board(db, {1: b["email"]})
    sign_in(api, a)
    assert api.client.get(f"/api/v1/groups/{other}").status_code == 404
    assert api.client.get(f"/api/v1/groups/{other}/members").status_code == 404
    assert (
        api.client.get(f"/api/v1/members/{user_id(db, b['email'])}/public-profile").status_code
        == 404
    )


def test_contact_details_follow_each_members_choice(api: Api, db: Session) -> None:
    owner = register_and_verify(api, phone="690000201")
    peer = register_and_verify(api)
    make_board(db, {2: owner["email"], 4: peer["email"]})
    owner_id = user_id(db, owner["email"])

    sign_in(api, peer)
    card = api.client.get(f"/api/v1/members/{owner_id}/public-profile").json()
    assert card["contact"] == {"phone": None, "whatsapp_url": None, "email": None}
    assert card["country"] is None

    sign_in(api, owner)
    api.client.patch("/api/v1/me", json={"whatsapp": "690000202"})
    api.client.patch("/api/v1/me/privacy", json={"whatsapp": "group", "country": "group"})

    sign_in(api, peer)
    card = api.client.get(f"/api/v1/members/{owner_id}/public-profile").json()
    assert card["contact"]["whatsapp_url"] == "https://wa.me/237690000202"
    assert card["contact"]["phone"] is None  # still private
    assert card["contact"]["email"] is None
    assert card["country"] == "CM"
    assert card["role"] == "guide"


def test_the_legend_and_a_member_of_their_board_always_see_each_others_contacts(
    api: Api, db: Session
) -> None:
    """Contact details flow Legend <-> board member even when set private."""
    legend = register_and_verify(api, phone="690000301")
    spark = register_and_verify(api, phone="690000302")
    builder = register_and_verify(api, phone="690000303")
    make_board(db, {1: legend["email"], 4: builder["email"], 8: spark["email"]})
    legend_id = user_id(db, legend["email"])
    spark_id = user_id(db, spark["email"])

    # The Legend sees the Spark's private phone and email.
    sign_in(api, legend)
    card = api.client.get(f"/api/v1/members/{spark_id}/public-profile").json()
    assert card["contact"]["phone"] is not None
    assert card["contact"]["email"] == spark["email"]

    # The Spark sees the Legend's contacts.
    sign_in(api, spark)
    card = api.client.get(f"/api/v1/members/{legend_id}/public-profile").json()
    assert card["contact"]["phone"] is not None
    assert card["contact"]["email"] == legend["email"]

    # Builder <-> Spark (neither is the Legend) stay private.
    sign_in(api, builder)
    card = api.client.get(f"/api/v1/members/{spark_id}/public-profile").json()
    assert card["contact"]["phone"] is None


def test_review_flow_records_who_decided(api: Api, db: Session) -> None:
    reviewer = register_and_verify(api, display_name="Esther Mbah")
    member = register_and_verify(api)
    group = make_board(db, {1: reviewer["email"], 8: member["email"]})
    db.add(
        GroupReviewer(
            group_id=group,
            user_id=user_id(db, reviewer["email"]),
            granted_by=user_id(db, reviewer["email"]),
        )
    )
    db.commit()
    member_id = user_id(db, member["email"])

    sign_in(api, member)
    assert (
        api.client.post(
            "/api/v1/status-reviews",
            json={"member_id": str(member_id), "review_type_code": "member_welcomed"},
        ).status_code
        == 403
    )

    sign_in(api, reviewer)
    opened = api.client.post(
        "/api/v1/status-reviews",
        json={"member_id": str(member_id), "review_type_code": "member_welcomed"},
    )
    assert opened.status_code == 201, opened.text
    review_id = opened.json()["id"]
    assert (
        api.client.get("/api/v1/status-reviews", params={"status": "pending"}).json()["items"][0][
            "id"
        ]
        == review_id
    )

    no_reason = api.client.post(
        f"/api/v1/status-reviews/{review_id}/decision", json={"decision": "decline"}
    )
    assert no_reason.status_code == 422
    decided = api.client.post(
        f"/api/v1/status-reviews/{review_id}/decision", json={"decision": "confirm"}
    )
    assert decided.status_code == 200
    assert decided.json()["decided_by"]["display_name"] == "Esther Mbah"
    assert (
        api.client.post(
            f"/api/v1/status-reviews/{review_id}/decision", json={"decision": "confirm"}
        ).status_code
        == 409
    )

    sign_in(api, member)
    board = api.client.get("/api/v1/groups/current").json()
    assert board["seats"][7]["status"] == "confirmed"
    assert board["seats"][7]["review"] == {"type_name": "Member welcomed", "status": "confirmed"}
    notes = api.client.get("/api/v1/dashboard/activity").json()["items"]
    assert notes[0]["event_type"] == "review.confirmed"


def test_a_member_cannot_hold_two_seats(api: Api, db: Session) -> None:
    member = register_and_verify(api)
    group = make_board(db, {3: member["email"]})
    from app.errors import ApiError

    with pytest.raises(ApiError) as err:
        apply_assignment(
            db,
            group_id=group,
            seat_index=5,
            user_id=user_id(db, member["email"]),
            actor=None,
            approver=None,
            reason="test",
        )
    assert err.value.status == 409


def test_dashboard_and_journey(api: Api, db: Session) -> None:
    member = register_and_verify(api, display_name="Kevin Ngu")
    make_board(db, {8: member["email"]})
    sign_in(api, member)
    summary = api.client.get("/api/v1/dashboard/summary").json()
    assert summary["initials"] == "KN"
    assert summary["role"] == "spark"
    assert summary["level"]["code"] == "GENESIS"
    assert summary["unread_notifications"] >= 1  # "group.assigned"
    states = [lvl["state"] for lvl in summary["journey"]["levels"]]
    assert states == ["current", "upcoming", "upcoming", "upcoming", "upcoming"]


def test_suspended_member_loses_access(api: Api, db: Session) -> None:
    member = register_and_verify(api)
    sign_in(api, member)
    db.execute(update(User).where(User.email == member["email"]).values(account_status="suspended"))
    db.commit()
    assert api.client.get("/api/v1/me").status_code == 401
