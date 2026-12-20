"""The public share-link view of a board: anyone may look, no sign-in."""

import uuid
from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, select, update
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import GroupPosition, User
from app.modules.board.service import apply_assignment, create_group, public_board
from tests.conftest import Api
from tests.helpers import register_and_verify

pytestmark = pytest.mark.db


@pytest.fixture
def db(app_engine: Engine) -> Iterator[Session]:
    with sessionmaker(bind=app_engine, expire_on_commit=False)() as session:
        yield session


def test_the_public_board_needs_no_session(api: Api, db: Session) -> None:
    emails = [register_and_verify(api)["email"] for _ in range(3)]
    group = create_group(db, name="GENESIS Share", level_code="GENESIS", actor=None, reason="test")
    for index, email in ((1, emails[0]), (2, emails[1]), (8, emails[2])):
        uid = db.execute(select(User.id).where(User.email == email)).scalar_one()
        apply_assignment(
            db,
            group_id=group.id,
            seat_index=index,
            user_id=uid,
            actor=None,
            approver=None,
            reason="test",
        )
    db.commit()

    response = api.client.get(f"/api/v1/boards/{group.id}")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["group"]["name"] == "GENESIS Share"
    assert len(body["seats"]) == 15
    assert body["filled"] == 3
    assert body["confirmed"] == 0
    legend = next(s for s in body["seats"] if s["index"] == 1)
    assert legend["role"] == "legend"
    assert legend["occupant"] is not None
    # The projection carries no contact details or reviews.
    assert set(legend["occupant"]) == {"member_id", "display_name", "initials"}
    assert "review" not in legend


def test_unknown_board_is_404(api: Api) -> None:
    response = api.client.get(f"/api/v1/boards/{uuid.uuid4()}")
    assert response.status_code == 404


def test_public_board_counts_confirmed_seats(db: Session) -> None:
    group = create_group(db, name="GENESIS Count", level_code="GENESIS", actor=None, reason="test")
    db.commit()
    db.execute(
        update(GroupPosition)
        .where(GroupPosition.group_id == group.id, GroupPosition.seat_index == 1)
        .values(status="confirmed")
    )
    db.commit()
    view = public_board(db, group)
    assert view.confirmed == 1
