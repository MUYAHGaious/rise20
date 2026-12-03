"""Board split mechanics: a full board splits into two successor boards."""

import uuid
from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, select, update
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import CommunityGroup, GroupPosition, User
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


def seat_user(db: Session, group_id: uuid.UUID, seat_index: int) -> uuid.UUID | None:
    return db.execute(
        select(GroupPosition.user_id).where(
            GroupPosition.group_id == group_id, GroupPosition.seat_index == seat_index
        )
    ).scalar_one_or_none()


def make_moderator(api: Api, db: Session, email: str) -> None:
    db.execute(update(User).where(User.email == email).values(role="moderator"))
    db.commit()


def test_a_full_board_splits_into_two_successor_boards(api: Api, db: Session) -> None:
    from sqlalchemy import text

    def clear_rate_limit() -> None:
        # The register route allows 10 sign-ups per IP per hour; this test needs 16.
        db.execute(text("DELETE FROM rate_limit"))
        db.commit()

    emails: list[str] = []
    for _ in range(15):
        clear_rate_limit()
        emails.append(register_and_verify(api)["email"])
    seats = {i + 1: emails[i] for i in range(15)}
    group = make_board(db, seats)

    clear_rate_limit()
    admin = register_and_verify(api)
    make_moderator(api, db, admin["email"])
    sign_in(api, admin)

    # The split vacates the old board, so read the old occupants first.
    expected = {i: seat_user(db, group, i) for i in (2, 4, 5, 8, 11)}

    response = api.client.post(f"/api/v1/groups/{group}/split")
    assert response.status_code == 200, response.text
    left = response.json()

    with Session(api.engine) as s:
        cg = s.get(CommunityGroup, group)
        assert cg is not None
        assert cg.status == "archived"
        successors = s.execute(
            select(CommunityGroup.name).where(
                CommunityGroup.name.in_(["GENESIS Left", "GENESIS Right"])
            )
        ).scalars().all()
        assert sorted(successors) == ["GENESIS Left", "GENESIS Right"]

    # Left board: Legend = old Guide (seat 2), Guides = old Builders (4, 5),
    # Builders = old Sparks (8-11), Spark seats open.
    assert left["seats"][0]["occupant"]["member_id"] == str(expected[2])
    assert left["seats"][1]["occupant"]["member_id"] == str(expected[4])
    assert left["seats"][2]["occupant"]["member_id"] == str(expected[5])
    assert left["seats"][3]["occupant"]["member_id"] == str(expected[8])
    assert left["seats"][6]["occupant"]["member_id"] == str(expected[11])
    assert left["seats"][7]["occupant"] is None


def test_a_board_that_is_not_full_cannot_split(api: Api, db: Session) -> None:
    legend = register_and_verify(api)
    spark = register_and_verify(api)
    group = make_board(db, {1: legend["email"], 8: spark["email"]})
    admin = register_and_verify(api)
    make_moderator(api, db, admin["email"])
    sign_in(api, admin)
    assert api.client.post(f"/api/v1/groups/{group}/split").status_code == 409


def test_confirming_the_last_spark_splits_the_board_on_its_own(api: Api, db: Session) -> None:
    from sqlalchemy import text

    def clear_rate_limit() -> None:
        db.execute(text("DELETE FROM rate_limit"))
        db.commit()

    emails: list[str] = []
    for _ in range(15):
        clear_rate_limit()
        emails.append(register_and_verify(api)["email"])
    seats = {i + 1: emails[i] for i in range(15)}
    group = make_board(db, seats)

    clear_rate_limit()
    admin = register_and_verify(api)
    make_moderator(api, db, admin["email"])
    sign_in(api, admin)

    # Confirm the Sparks one by one; only the last one may split the board.
    for seat_index in range(8, 16):
        member = user_id(db, emails[seat_index - 1])
        opened = api.client.post(
            "/api/v1/status-reviews",
            json={"member_id": str(member), "review_type_code": "member_welcomed"},
        )
        assert opened.status_code == 201, opened.text
        decided = api.client.post(
            f"/api/v1/status-reviews/{opened.json()['id']}/decision",
            json={"decision": "confirm"},
        )
        assert decided.status_code == 200, decided.text
        with Session(api.engine) as s:
            cg = s.get(CommunityGroup, group)
            assert cg is not None
            expected = "archived" if seat_index == 15 else "active"
            assert cg.status == expected, f"seat {seat_index}: board is {cg.status}"
