"""Gifting board: gifts, confirmations, disputes and the automatic board split."""

import uuid
from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, select, update
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import CommunityGroup, GroupPosition, User
from app.modules.board.gifting import confirm_gift, create_gift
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


def seat_user(db: Session, group_id: uuid.UUID, seat_index: int) -> uuid.UUID:
    return db.execute(
        select(GroupPosition.user_id).where(
            GroupPosition.group_id == group_id, GroupPosition.seat_index == seat_index
        )
    ).scalar_one()


def make_moderator(api: Api, db: Session, email: str) -> None:
    db.execute(update(User).where(User.email == email).values(role="moderator"))
    db.commit()


def test_a_spark_can_record_a_gift_to_the_legend(api: Api, db: Session) -> None:
    legend = register_and_verify(api)
    spark = register_and_verify(api)
    group = make_board(db, {1: legend["email"], 8: spark["email"]})
    sign_in(api, spark)
    response = api.client.post("/api/v1/gifts", json={"group_id": str(group)})
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["amount"] == 300  # GENESIS entry, in cents
    assert body["status"] == "pending"
    assert body["giver"]["member_id"] == str(user_id(db, spark["email"]))
    assert body["recipient"]["member_id"] == str(user_id(db, legend["email"]))


def test_only_a_spark_on_the_board_can_send_a_gift(api: Api, db: Session) -> None:
    legend = register_and_verify(api)
    guide = register_and_verify(api)
    outsider = register_and_verify(api)
    group = make_board(db, {1: legend["email"], 2: guide["email"]})
    sign_in(api, guide)
    assert api.client.post("/api/v1/gifts", json={"group_id": str(group)}).status_code == 409
    sign_in(api, outsider)
    assert api.client.post("/api/v1/gifts", json={"group_id": str(group)}).status_code == 409


def test_a_spark_cannot_send_two_gifts_on_the_same_board(api: Api, db: Session) -> None:
    legend = register_and_verify(api)
    spark = register_and_verify(api)
    group = make_board(db, {1: legend["email"], 8: spark["email"]})
    sign_in(api, spark)
    assert api.client.post("/api/v1/gifts", json={"group_id": str(group)}).status_code == 201
    assert api.client.post("/api/v1/gifts", json={"group_id": str(group)}).status_code == 409


def test_only_the_legend_can_confirm_a_gift(api: Api, db: Session) -> None:
    legend = register_and_verify(api)
    spark = register_and_verify(api)
    other = register_and_verify(api)
    group = make_board(db, {1: legend["email"], 8: spark["email"]})
    sign_in(api, spark)
    gift_id = api.client.post("/api/v1/gifts", json={"group_id": str(group)}).json()["id"]

    sign_in(api, other)
    assert api.client.post(f"/api/v1/gifts/{gift_id}/confirm").status_code == 403
    sign_in(api, spark)
    assert api.client.post(f"/api/v1/gifts/{gift_id}/confirm").status_code == 403

    sign_in(api, legend)
    confirmed = api.client.post(f"/api/v1/gifts/{gift_id}/confirm")
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "confirmed"
    assert confirmed.json()["confirmed_by"] == str(user_id(db, legend["email"]))
    assert api.client.post(f"/api/v1/gifts/{gift_id}/confirm").status_code == 409


def test_a_gift_can_be_disputed_and_resolved(api: Api, db: Session) -> None:
    legend = register_and_verify(api)
    spark = register_and_verify(api)
    group = make_board(db, {1: legend["email"], 8: spark["email"]})
    sign_in(api, spark)
    gift_id = api.client.post("/api/v1/gifts", json={"group_id": str(group)}).json()["id"]

    sign_in(api, spark)
    disputed = api.client.post(
        f"/api/v1/gifts/{gift_id}/dispute", json={"reason": "I never received it"}
    )
    assert disputed.status_code == 200, disputed.text
    assert disputed.json()["status"] == "disputed"
    assert disputed.json()["dispute_reason"] == "I never received it"

    sign_in(api, spark)
    assert (
        api.client.post(f"/api/v1/gifts/{gift_id}/resolve", json={"note": "resolved"}).status_code
        == 403
    )
    moderator = register_and_verify(api)
    make_moderator(api, db, moderator["email"])
    sign_in(api, moderator)
    resolved = api.client.post(
        f"/api/v1/gifts/{gift_id}/resolve", json={"note": "Gift confirmed after review"}
    )
    assert resolved.status_code == 200, resolved.text
    assert resolved.json()["status"] == "resolved"
    assert resolved.json()["resolution_note"] == "Gift confirmed after review"


def test_a_full_board_splits_into_two_successor_boards(api: Api, db: Session) -> None:
    emails = [register_and_verify(api)["email"] for _ in range(15)]
    seats = {i + 1: emails[i] for i in range(15)}
    group = make_board(db, seats)
    legend_id = seat_user(db, group, 1)

    # All eight Sparks confirm their gifts (directly, to keep the test focused).
    with Session(api.engine) as s:
        for seat_index in range(8, 16):
            g = create_gift(
                s,
                group_id=group,
                giver_user_id=seat_user(s, group, seat_index),
                actor=seat_user(s, group, seat_index),
            )
            confirm_gift(s, g.id, legend_id)
        s.commit()

    admin = register_and_verify(api)
    make_moderator(api, db, admin["email"])
    sign_in(api, admin)
    response = api.client.post(f"/api/v1/groups/{group}/split")
    assert response.status_code == 200, response.text
    left = response.json()

    with Session(api.engine) as s:
        assert s.get(CommunityGroup, group).status == "completed"
        new_groups = s.execute(
            select(CommunityGroup).where(CommunityGroup.level_id == 2)
        ).scalars().all()
        assert len(new_groups) == 2

    # Left board: Legend = old Guide (seat 2), Guides = old Builders (4, 5),
    # Builders = old Sparks (8-11), Spark seats open.
    assert left["seats"][0]["occupant"]["member_id"] == str(seat_user(db, group, 2))
    assert left["seats"][1]["occupant"]["member_id"] == str(seat_user(db, group, 4))
    assert left["seats"][2]["occupant"]["member_id"] == str(seat_user(db, group, 5))
    assert left["seats"][3]["occupant"]["member_id"] == str(seat_user(db, group, 8))
    assert left["seats"][6]["occupant"]["member_id"] == str(seat_user(db, group, 11))
    assert left["seats"][7]["occupant"] is None


def test_a_board_that_is_not_full_cannot_split(api: Api, db: Session) -> None:
    legend = register_and_verify(api)
    spark = register_and_verify(api)
    group = make_board(db, {1: legend["email"], 8: spark["email"]})
    admin = register_and_verify(api)
    make_moderator(api, db, admin["email"])
    sign_in(api, admin)
    assert api.client.post(f"/api/v1/groups/{group}/split").status_code == 409
