"""Board split mechanics: a full board splits into two successor boards."""

import uuid
from collections.abc import Generator, Iterator
from contextlib import contextmanager

import pytest
from sqlalchemy import Engine, select, update
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import CommunityGroup, CommunityLevel, GroupPosition, User
from app.modules.board.service import apply_assignment, create_group
from tests.conftest import Api
from tests.helpers import PASSWORD, new_invitation, register, register_and_verify, sign_in

pytestmark = pytest.mark.db


@pytest.fixture
def db(app_engine: Engine) -> Iterator[Session]:
    with sessionmaker(bind=app_engine, expire_on_commit=False)() as session:
        yield session


def user_id(db: Session, email: str) -> uuid.UUID:
    return db.execute(select(User.id).where(User.email == email)).scalar_one()


@contextmanager
def _isolate_level_boards(
    db: Session, level_code: str, keep_ids: set[uuid.UUID] | None = None
) -> Generator[None]:
    """Temporarily archive other active boards at `level_code` for deterministic tests."""
    keep = keep_ids or set()
    lv = db.execute(select(CommunityLevel).where(CommunityLevel.code == level_code)).scalar_one()
    stmt = select(CommunityGroup.id).where(
        CommunityGroup.level_id == lv.id,
        CommunityGroup.status == "active",
    )
    if keep:
        stmt = stmt.where(CommunityGroup.id.not_in(keep))
    other_ids = list(db.execute(stmt).scalars())
    if other_ids:
        db.execute(
            update(CommunityGroup).where(CommunityGroup.id.in_(other_ids)).values(status="archived")
        )
        db.commit()
    try:
        yield
    finally:
        if other_ids:
            db.execute(
                update(CommunityGroup)
                .where(CommunityGroup.id.in_(other_ids))
                .values(status="active")
            )
            db.commit()


def make_board(db: Session, seats: dict[int, str], level_code: str = "GENESIS") -> uuid.UUID:
    group = create_group(
        db,
        name=f"{level_code} Board {uuid.uuid4().hex[:4]}",
        level_code=level_code,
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


def seat_status(db: Session, group_id: uuid.UUID, seat_index: int) -> str:
    return db.execute(
        select(GroupPosition.status).where(
            GroupPosition.group_id == group_id, GroupPosition.seat_index == seat_index
        )
    ).scalar_one()


def _seat_index_of(db: Session, group_id: uuid.UUID, member_id: uuid.UUID) -> int | None:
    return db.execute(
        select(GroupPosition.seat_index).where(
            GroupPosition.group_id == group_id, GroupPosition.user_id == member_id
        )
    ).scalar_one_or_none()


def _vacate_user_seat(db: Session, group_id: uuid.UUID, member_id: uuid.UUID) -> None:
    idx = _seat_index_of(db, group_id, member_id)
    if idx is not None:
        apply_assignment(
            db,
            group_id=group_id,
            seat_index=idx,
            user_id=None,
            actor=None,
            approver=None,
            reason="test cleanup",
        )
        db.commit()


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
    expected = {i: seat_user(db, group, i) for i in (1, 2, 4, 5, 8, 11)}

    response = api.client.post(f"/api/v1/groups/{group}/split")
    assert response.status_code == 200, response.text
    left = response.json()

    with Session(api.engine) as s:
        cg = s.get(CommunityGroup, group)
        assert cg is not None
        assert cg.status == "archived"
        successors = (
            s.execute(
                select(CommunityGroup.name).where(
                    CommunityGroup.name.in_(["GENESIS Left", "GENESIS Right"])
                )
            )
            .scalars()
            .all()
        )
        assert sorted(successors) == ["GENESIS Left", "GENESIS Right"]

    # Left board: same GENESIS level, Legend = old Guide (seat 2), Guides = old Builders (4, 5),
    # Builders = old Sparks (8-11), Spark seats 8-15 open.
    assert left["group"]["level"]["code"] == "GENESIS"
    assert left["seats"][0]["occupant"]["member_id"] == str(expected[2])
    assert left["seats"][1]["occupant"]["member_id"] == str(expected[4])
    assert left["seats"][2]["occupant"]["member_id"] == str(expected[5])
    assert left["seats"][3]["occupant"]["member_id"] == str(expected[8])
    assert left["seats"][6]["occupant"]["member_id"] == str(expected[11])
    assert left["seats"][7]["occupant"] is None
    assert left["seats"][8]["occupant"] is None

    # The old Legend receives a compulsory upgrade offer for a SEPARATE IGNITE board
    # (never a same-level split child like GENESIS Left / GENESIS Right).
    sign_in(api, {"email": emails[0], "password": PASSWORD})
    pending = api.client.get("/api/v1/board-upgrades/pending")
    assert pending.status_code == 200, pending.text
    offer = pending.json()["offer"]
    assert offer is not None
    assert offer["target_board"]["level"]["code"] == "IGNITE"
    assert offer["target_board"]["name"] not in ("GENESIS Left", "GENESIS Right")
    assert offer["target_board"]["id"] != str(group)
    assert offer["status"] == "pending"

    accepted = api.client.post(
        f"/api/v1/board-upgrades/{offer['id']}/decision", json={"decision": "accept"}
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["status"] == "accepted"
    target_id = uuid.UUID(offer["target_board"]["id"])
    assert expected[1] is not None
    assert _seat_index_of(db, target_id, expected[1]) is not None
    assert api.client.get("/api/v1/board-upgrades/pending").json() == {"offer": None}
    # Clean up extra seat on IGNITE board so migration downgrade stays clean.
    _vacate_user_seat(db, target_id, expected[1])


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


# ---------------------------------------------------------------- gifts (brief §7)


def test_a_spark_records_a_gift_and_the_legend_confirms_it(api: Api, db: Session) -> None:
    legend = register_and_verify(api)
    spark = register_and_verify(api)
    group = make_board(db, {1: legend["email"], 8: spark["email"]})
    sign_in(api, spark)

    created = api.client.post("/api/v1/gifts", json={"group_id": str(group)})
    assert created.status_code == 201, created.text
    gift = created.json()
    assert gift["amount"] == 300  # GENESIS entry amount, cents
    assert gift["status"] == "pending"
    assert gift["giver"]["display_name"] == spark["display_name"]
    assert gift["recipient"]["display_name"] == legend["display_name"]

    # A Spark has one open gift per board.
    again = api.client.post("/api/v1/gifts", json={"group_id": str(group)})
    assert again.status_code == 409

    # The giver cannot confirm their own gift.
    wrong = api.client.post(f"/api/v1/gifts/{gift['id']}/confirm")
    assert wrong.status_code == 403

    sign_in(api, legend)
    confirmed = api.client.post(f"/api/v1/gifts/{gift['id']}/confirm")
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "confirmed"


def test_confirming_a_gift_confirms_the_giver_seat_without_staff(api: Api, db: Session) -> None:
    """The whole welcome chain runs on the gift confirmation alone (§7-§8)."""
    legend = register_and_verify(api)
    spark = register_and_verify(api)
    group = make_board(db, {1: legend["email"], 8: spark["email"]})
    sign_in(api, spark)
    gift = api.client.post("/api/v1/gifts", json={"group_id": str(group)}).json()

    def seat_status() -> str:
        with Session(api.engine) as s:
            return s.execute(
                select(GroupPosition.status).where(
                    GroupPosition.group_id == group,
                    GroupPosition.user_id == user_id(s, spark["email"]),
                )
            ).scalar_one()

    assert seat_status() == "pending"  # assigned seats start pending
    sign_in(api, legend)
    assert api.client.post(f"/api/v1/gifts/{gift['id']}/confirm").status_code == 200
    assert seat_status() == "confirmed"  # no review, no staff: the gift did it


def test_a_gift_dispute_is_resolved_by_staff(api: Api, db: Session) -> None:
    legend = register_and_verify(api)
    spark = register_and_verify(api)
    group = make_board(db, {1: legend["email"], 8: spark["email"]})
    sign_in(api, spark)
    gift = api.client.post("/api/v1/gifts", json={"group_id": str(group)}).json()

    disputed = api.client.post(
        f"/api/v1/gifts/{gift['id']}/dispute", json={"reason": "The amount was wrong."}
    )
    assert disputed.status_code == 200, disputed.text
    assert disputed.json()["status"] == "disputed"

    # A member who is not a party cannot dispute or resolve.
    sign_in(api, legend)
    outsider_resolve = api.client.post(
        f"/api/v1/gifts/{gift['id']}/resolve", json={"note": "Settled."}
    )
    assert outsider_resolve.status_code == 403  # legend is a party but resolve is staff-only

    admin = register_and_verify(api)
    make_moderator(api, db, admin["email"])
    sign_in(api, admin)
    resolved = api.client.post(f"/api/v1/gifts/{gift['id']}/resolve", json={"note": "Settled."})
    assert resolved.status_code == 200, resolved.text
    assert resolved.json()["status"] == "resolved"


def test_only_a_spark_on_the_board_can_send_a_gift(api: Api, db: Session) -> None:
    legend = register_and_verify(api)
    guide = register_and_verify(api)
    stranger = register_and_verify(api)
    group = make_board(db, {1: legend["email"], 2: guide["email"]})
    sign_in(api, guide)
    # A Guide (not a Spark) cannot send.
    assert api.client.post("/api/v1/gifts", json={"group_id": str(group)}).status_code == 409
    sign_in(api, stranger)
    # A member on no board cannot send either.
    assert api.client.post("/api/v1/gifts", json={"group_id": str(group)}).status_code == 409


# ---------------------------------------------------------------- upline (brief §3-§4)


def test_confirming_an_invitation_seats_the_member_on_the_upline_board(
    api: Api, db: Session
) -> None:
    """A new member lands on the upline's board automatically: no staff needed (§3)."""
    upline = register_and_verify(api)
    upline_id = user_id(db, upline["email"])
    # Seat the upline on a board first (as staff would for the first members).
    group = make_board(db, {1: upline["email"]})

    joined = register(api, invitation_token=new_invitation(api, inviter=upline_id))
    # Before confirming: no seat yet.
    assert seat_user(db, group, 8) is None
    token = api.link_token(joined["email"])
    verified = api.client.post("/api/v1/auth/verify-email", json={"token": token})
    assert verified.status_code == 200, verified.text

    new_id = user_id(db, joined["email"])
    assert seat_user(db, group, 8) == new_id  # lowest open Spark seat


def test_a_newcomer_takes_a_builder_seat_when_the_sparks_are_full(api: Api, db: Session) -> None:
    """With every Spark seat taken, the next invitee joins as a Builder (§3)."""
    from sqlalchemy import text

    def clear_rate_limit() -> None:
        db.execute(text("DELETE FROM rate_limit"))
        db.commit()

    upline = register_and_verify(api)
    upline_id = user_id(db, upline["email"])
    clear_rate_limit()
    spark_emails: list[str] = []
    for _ in range(8):
        clear_rate_limit()
        spark_emails.append(register_and_verify(api)["email"])
    # Legend + all 8 Sparks; Builder seats 4-7 open.
    group = make_board(db, {1: upline["email"], **{i + 8: e for i, e in enumerate(spark_emails)}})

    clear_rate_limit()
    joined = register(api, invitation_token=new_invitation(api, inviter=upline_id))
    token = api.link_token(joined["email"])
    assert api.client.post("/api/v1/auth/verify-email", json={"token": token}).status_code == 200
    assert seat_user(db, group, 4) == user_id(db, joined["email"])  # lowest open Builder seat


def test_a_newcomer_joins_the_inviters_branch(api: Api, db: Session) -> None:
    """An invitee follows their inviter's side: right stays right, left stays left."""
    legend = register_and_verify(api)
    host = register_and_verify(api)  # a Builder on the right branch (seat 6)
    group = make_board(db, {1: legend["email"], 6: host["email"]})
    host_id = user_id(db, host["email"])

    joined = register_and_verify(api, invitation_token=new_invitation(api, inviter=host_id))
    assert seat_user(db, group, 12) == user_id(db, joined["email"])  # right Spark, not 8

    other = register_and_verify(api)  # a Builder on the left branch (seat 4)
    db.execute(
        update(GroupPosition)
        .where(GroupPosition.group_id == group, GroupPosition.seat_index == 4)
        .values(user_id=user_id(db, other["email"]), status="confirmed")
    )
    db.commit()
    left_join = register_and_verify(
        api, invitation_token=new_invitation(api, inviter=user_id(db, other["email"]))
    )
    assert seat_user(db, group, 8) == user_id(db, left_join["email"])  # left Spark


def test_a_newcomer_crosses_branches_when_the_inviters_side_is_full(api: Api, db: Session) -> None:
    """When every right Spark is taken, the next right-side invitee takes a left Spark."""
    legend = register_and_verify(api)
    host = register_and_verify(api)
    right_sparks = [register_and_verify(api)["email"] for _ in range(4)]
    group = make_board(
        db,
        {1: legend["email"], 6: host["email"], **{i + 12: e for i, e in enumerate(right_sparks)}},
    )
    joined = register_and_verify(
        api, invitation_token=new_invitation(api, inviter=user_id(db, host["email"]))
    )
    assert seat_user(db, group, 8) == user_id(db, joined["email"])  # lowest left Spark


def test_the_legend_confirms_a_pending_seat_from_the_board(api: Api, db: Session) -> None:
    """Seat 1 confirms a pending member with one call; others may not."""
    legend = register_and_verify(api)
    spark = register_and_verify(api)
    builder = register_and_verify(api)
    group = make_board(db, {1: legend["email"], 4: builder["email"], 8: spark["email"]})
    assert seat_user(db, group, 8) == user_id(db, spark["email"])

    sign_in(api, builder)  # a Builder is not the Legend
    assert api.client.post("/api/v1/groups/current/seats/8/confirm").status_code == 403

    sign_in(api, legend)
    res = api.client.post("/api/v1/groups/current/seats/8/confirm")
    assert res.status_code == 200
    assert seat_status(db, group, 8) == "confirmed"
    # Confirming twice is refused.
    assert api.client.post("/api/v1/groups/current/seats/8/confirm").status_code == 409


def test_a_member_with_no_upline_board_stays_unseated(api: Api, db: Session) -> None:
    """An invitee of a member who sits on no board is left for staff to place."""
    stranger = register_and_verify(api)  # on no board
    stranger_id = user_id(db, stranger["email"])
    joined = register_and_verify(api, invitation_token=new_invitation(api, inviter=stranger_id))
    with Session(api.engine) as s:
        seated = s.execute(
            select(GroupPosition.id).where(GroupPosition.user_id == user_id(s, joined["email"]))
        ).scalar_one_or_none()
    assert seated is None


def test_a_second_confirmation_does_not_seat_the_member_twice(api: Api, db: Session) -> None:
    upline = register_and_verify(api)
    upline_id = user_id(db, upline["email"])
    group = make_board(db, {1: upline["email"]})
    joined = register_and_verify(api, invitation_token=new_invitation(api, inviter=upline_id))
    new_id = user_id(db, joined["email"])
    assert seat_user(db, group, 8) == new_id
    # Only one seat taken: the next Spark seat is still open.
    assert seat_user(db, group, 9) is None


def test_the_inviter_becomes_the_upline(api: Api, db: Session) -> None:
    inviter = register_and_verify(api)
    inviter_id = user_id(db, inviter["email"])
    token = new_invitation(api, inviter=inviter_id)
    joined = register_and_verify(api, invitation_token=token)
    sign_in(api, joined)
    me = api.client.get("/api/v1/me").json()
    assert me["upline"]["member_id"] == str(inviter_id)


def test_two_confirmed_invites_advance_the_upline_seat(api: Api, db: Session) -> None:
    from sqlalchemy import text

    def clear_rate_limit() -> None:
        db.execute(text("DELETE FROM rate_limit"))
        db.commit()

    upline = register_and_verify(api)
    upline_id = user_id(db, upline["email"])
    clear_rate_limit()
    first = register_and_verify(api, invitation_token=new_invitation(api, inviter=upline_id))
    clear_rate_limit()
    second = register_and_verify(api, invitation_token=new_invitation(api, inviter=upline_id))

    # The upline gets a pending seat; the two invitees get pending seats too.
    group = make_board(
        db,
        {
            1: register_and_verify(api)["email"],
            8: upline["email"],
            9: first["email"],
            10: second["email"],
        },
    )
    with Session(api.engine) as s:
        pos = s.execute(
            select(GroupPosition).where(
                GroupPosition.group_id == group, GroupPosition.user_id == upline_id
            )
        ).scalar_one()
        assert pos.status == "pending"

    admin = register_and_verify(api)
    make_moderator(api, db, admin["email"])
    sign_in(api, admin)

    def confirm(email: str) -> None:
        member = user_id(db, email)
        opened = api.client.post(
            "/api/v1/status-reviews",
            json={"member_id": str(member), "review_type_code": "member_welcomed"},
        )
        decided = api.client.post(
            f"/api/v1/status-reviews/{opened.json()['id']}/decision",
            json={"decision": "confirm"},
        )
        assert decided.status_code == 200, decided.text

    confirm(first["email"])
    with Session(api.engine) as s:
        pos = s.execute(
            select(GroupPosition).where(
                GroupPosition.group_id == group, GroupPosition.user_id == upline_id
            )
        ).scalar_one()
        assert pos.status == "pending"  # one is not enough

    confirm(second["email"])
    with Session(api.engine) as s:
        pos = s.execute(
            select(GroupPosition).where(
                GroupPosition.group_id == group, GroupPosition.user_id == upline_id
            )
        ).scalar_one()
        assert pos.status == "confirmed"  # two invited members confirmed (§4)


# ---------------------------------------------------------------- apex completion (brief §12)


def test_a_full_apex_board_completes_instead_of_splitting(api: Api, db: Session) -> None:
    from sqlalchemy import text

    def clear_rate_limit() -> None:
        db.execute(text("DELETE FROM rate_limit"))
        db.commit()

    emails: list[str] = []
    for _ in range(15):
        clear_rate_limit()
        emails.append(register_and_verify(api)["email"])
    seats = {i + 1: emails[i] for i in range(15)}
    group = make_board(db, seats, level_code="APEX")

    clear_rate_limit()
    admin = register_and_verify(api)
    make_moderator(api, db, admin["email"])
    sign_in(api, admin)

    # Confirm all Sparks: the last one must complete the board, not split it.
    for seat_index in range(8, 16):
        member = user_id(db, emails[seat_index - 1])
        opened = api.client.post(
            "/api/v1/status-reviews",
            json={"member_id": str(member), "review_type_code": "member_welcomed"},
        )
        decided = api.client.post(
            f"/api/v1/status-reviews/{opened.json()['id']}/decision",
            json={"decision": "confirm"},
        )
        assert decided.status_code == 200, decided.text

    with Session(api.engine) as s:
        cg = s.get(CommunityGroup, group)
        assert cg is not None
        assert cg.status == "completed"
        # No successor boards were created.
        assert (
            s.execute(select(CommunityGroup).where(CommunityGroup.name.like("APEX Left%")))
            .scalars()
            .all()
            == []
        )


# ---------------------------------------------------------------- independent side splits


def _register_many(api: Api, db: Session, count: int) -> list[str]:
    from sqlalchemy import text

    emails: list[str] = []
    for _ in range(count):
        db.execute(text("DELETE FROM rate_limit"))
        db.commit()
        emails.append(register_and_verify(api)["email"])
    return emails


def _confirm_review(api: Api, db: Session, email: str) -> None:
    member = user_id(db, email)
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


def _group_ids(db: Session) -> set[uuid.UUID]:
    return set(db.execute(select(CommunityGroup.id)).scalars())


def _new_groups(s: Session, before: set[uuid.UUID]) -> list[CommunityGroup]:
    return list(
        s.execute(
            select(CommunityGroup)
            .where(CommunityGroup.id.not_in(before))
            .order_by(CommunityGroup.created_at, CommunityGroup.name)
        ).scalars()
    )


def test_left_side_splits_on_its_own_without_waiting_for_right(api: Api, db: Session) -> None:
    emails = _register_many(api, db, 12)  # 1 legend + 7 left + 3 right + 1 moderator
    seat_map = {
        1: emails[0],
        2: emails[1],
        4: emails[2],
        5: emails[3],
        8: emails[4],
        9: emails[5],
        10: emails[6],
        11: emails[7],
        3: emails[8],
        6: emails[9],
        12: emails[10],
    }
    group = make_board(db, seat_map)
    before = _group_ids(db)
    expected = {s: user_id(db, e) for s, e in seat_map.items()}

    make_moderator(api, db, emails[11])
    sign_in(api, {"email": emails[11], "password": PASSWORD})

    for s in (8, 9, 10, 11):
        _confirm_review(api, db, seat_map[s])

    with Session(api.engine) as s:
        cg = s.get(CommunityGroup, group)
        assert cg is not None
        assert cg.status == "active"
        assert cg.left_split_at is not None
        assert cg.right_split_at is None
        created = _new_groups(s, before)
        assert len(created) == 1
        assert created[0].name == "GENESIS Left"
        left = created[0]
        # Left branch promoted 2->1, 4->2, 5->3, 8..11->4..7; Sparks 8..15 open.
        assert seat_user(s, left.id, 1) == expected[2]
        assert seat_user(s, left.id, 2) == expected[4]
        assert seat_user(s, left.id, 3) == expected[5]
        assert seat_user(s, left.id, 4) == expected[8]
        assert seat_user(s, left.id, 5) == expected[9]
        assert seat_user(s, left.id, 6) == expected[10]
        assert seat_user(s, left.id, 7) == expected[11]
        for open_seat in range(8, 16):
            assert seat_user(s, left.id, open_seat) is None
        # Original board keeps Legend and Right branch intact, Left vacated.
        assert seat_user(s, group, 1) == expected[1]
        assert seat_user(s, group, 3) == expected[3]
        assert seat_user(s, group, 6) == expected[6]
        assert seat_user(s, group, 12) == expected[12]
        for left_seat in (2, 4, 5, 8, 9, 10, 11):
            assert seat_user(s, group, left_seat) is None


def test_right_side_splits_on_its_own_without_waiting_for_left(api: Api, db: Session) -> None:
    emails = _register_many(api, db, 11)  # 1 legend + 2 left + 7 right + 1 moderator
    seat_map = {
        1: emails[0],
        2: emails[1],
        4: emails[2],
        3: emails[3],
        6: emails[4],
        7: emails[5],
        12: emails[6],
        13: emails[7],
        14: emails[8],
        15: emails[9],
    }
    group = make_board(db, seat_map)
    before = _group_ids(db)
    expected = {s: user_id(db, e) for s, e in seat_map.items()}

    make_moderator(api, db, emails[10])
    sign_in(api, {"email": emails[10], "password": PASSWORD})

    for s in (12, 13, 14, 15):
        _confirm_review(api, db, seat_map[s])

    with Session(api.engine) as s:
        cg = s.get(CommunityGroup, group)
        assert cg is not None
        assert cg.status == "active"
        assert cg.right_split_at is not None
        assert cg.left_split_at is None
        created = _new_groups(s, before)
        assert len(created) == 1
        assert created[0].name == "GENESIS Right"
        right = created[0]
        # Right branch promoted 3->1, 6->2, 7->3, 12..15->4..7; Sparks 8..15 open.
        assert seat_user(s, right.id, 1) == expected[3]
        assert seat_user(s, right.id, 2) == expected[6]
        assert seat_user(s, right.id, 3) == expected[7]
        assert seat_user(s, right.id, 4) == expected[12]
        assert seat_user(s, right.id, 5) == expected[13]
        assert seat_user(s, right.id, 6) == expected[14]
        assert seat_user(s, right.id, 7) == expected[15]
        for open_seat in range(8, 16):
            assert seat_user(s, right.id, open_seat) is None
        # Original board keeps Legend and Left branch intact.
        assert seat_user(s, group, 1) == expected[1]
        assert seat_user(s, group, 2) == expected[2]
        assert seat_user(s, group, 4) == expected[4]
        for right_seat in (3, 6, 7, 12, 13, 14, 15):
            assert seat_user(s, group, right_seat) is None


def test_after_one_side_splits_newcomers_fill_the_other_side_and_second_split_archives_board(
    api: Api, db: Session
) -> None:
    emails = _register_many(api, db, 15)  # 1 legend + 7 left + 6 right + 1 moderator
    seat_map = {
        1: emails[0],
        2: emails[1],
        4: emails[2],
        5: emails[3],
        8: emails[4],
        9: emails[5],
        10: emails[6],
        11: emails[7],
        3: emails[8],
        6: emails[9],
        7: emails[10],
        12: emails[11],
        13: emails[12],
        14: emails[13],
    }
    group = make_board(db, seat_map)
    legend_id = user_id(db, seat_map[1])

    make_moderator(api, db, emails[14])
    sign_in(api, {"email": emails[14], "password": PASSWORD})

    # Left splits first.
    for s in (8, 9, 10, 11):
        _confirm_review(api, db, seat_map[s])

    with Session(api.engine) as s:
        cg = s.get(CommunityGroup, group)
        assert cg is not None
        assert cg.status == "active"
        assert cg.left_split_at is not None

    # Legend invites a newcomer: must land on Right Spark 15, NOT vacated Left seat 8.
    from sqlalchemy import text

    db.execute(text("DELETE FROM rate_limit"))
    db.commit()
    newcomer = register_and_verify(api, invitation_token=new_invitation(api, inviter=legend_id))
    assert seat_user(db, group, 15) == user_id(db, newcomer["email"])
    assert seat_user(db, group, 8) is None

    # Now confirm Right's 4 Sparks -> GENESIS Right created, archived.
    # Legend already got their compulsory IGNITE offer when Left split (4 Sparks).
    before_right = _group_ids(db)
    sign_in(api, {"email": emails[14], "password": PASSWORD})
    for email in (seat_map[12], seat_map[13], seat_map[14], newcomer["email"]):
        _confirm_review(api, db, email)

    with Session(api.engine) as s:
        cg = s.get(CommunityGroup, group)
        assert cg is not None
        assert cg.status == "archived"
        assert cg.left_split_at is not None
        assert cg.right_split_at is not None
        created = _new_groups(s, before_right)
        assert len(created) == 1
        assert created[0].name == "GENESIS Right"
        assert seat_user(s, created[0].id, 8) is None

    sign_in(api, {"email": seat_map[1], "password": PASSWORD})
    offer = api.client.get("/api/v1/board-upgrades/pending").json()["offer"]
    assert offer is not None
    assert offer["target_board"]["level"]["code"] == "IGNITE"
    assert offer["target_board"]["name"] not in ("GENESIS Left", "GENESIS Right")
    accepted = api.client.post(
        f"/api/v1/board-upgrades/{offer['id']}/decision", json={"decision": "accept"}
    )
    assert accepted.status_code == 200, accepted.text
    target_id = uuid.UUID(offer["target_board"]["id"])
    assert legend_id in (seat_user(db, target_id, 1), seat_user(db, target_id, 8))


def test_one_side_full_with_empty_other_side_keeps_legend_on_original_board(
    api: Api, db: Session
) -> None:
    emails = _register_many(api, db, 9)  # 1 legend + 7 left + 1 moderator
    seat_map = {
        1: emails[0],
        2: emails[1],
        4: emails[2],
        5: emails[3],
        8: emails[4],
        9: emails[5],
        10: emails[6],
        11: emails[7],
    }
    group = make_board(db, seat_map)
    before = _group_ids(db)
    legend_id = user_id(db, seat_map[1])

    make_moderator(api, db, emails[8])
    sign_in(api, {"email": emails[8], "password": PASSWORD})

    for s in (8, 9, 10, 11):
        _confirm_review(api, db, seat_map[s])

    with Session(api.engine) as s:
        cg = s.get(CommunityGroup, group)
        assert cg is not None
        assert cg.status == "active"
        assert cg.left_split_at is not None
        assert cg.right_split_at is None
        assert seat_user(s, group, 1) == legend_id
        created = _new_groups(s, before)
        assert len(created) == 1
        assert created[0].name == "GENESIS Left"
        assert seat_user(s, created[0].id, 8) is None


def test_manual_staff_split_works_when_only_one_side_is_full(api: Api, db: Session) -> None:
    emails = _register_many(api, db, 9)  # 1 legend + 7 left + 1 moderator
    seat_map = {
        1: emails[0],
        2: emails[1],
        4: emails[2],
        5: emails[3],
        8: emails[4],
        9: emails[5],
        10: emails[6],
        11: emails[7],
    }
    group = make_board(db, seat_map)
    expected = {s: user_id(db, e) for s, e in seat_map.items()}

    make_moderator(api, db, emails[8])
    sign_in(api, {"email": emails[8], "password": PASSWORD})

    response = api.client.post(f"/api/v1/groups/{group}/split")
    assert response.status_code == 200, response.text
    left = response.json()
    assert left["group"]["name"] == "GENESIS Left"
    assert left["seats"][0]["occupant"]["member_id"] == str(expected[2])
    assert left["seats"][6]["occupant"]["member_id"] == str(expected[11])
    assert left["seats"][7]["occupant"] is None

    with Session(api.engine) as s:
        cg = s.get(CommunityGroup, group)
        assert cg is not None
        assert cg.status == "active"
        assert cg.left_split_at is not None
        assert cg.right_split_at is None


def test_legend_confirming_final_spark_gets_upgrade_offer_and_can_accept(
    api: Api, db: Session
) -> None:
    emails = _register_many(api, db, 15)
    seats = {i + 1: emails[i] for i in range(15)}
    group = make_board(db, seats)
    legend_id = user_id(db, emails[0])

    sign_in(api, {"email": emails[0], "password": PASSWORD})

    # Confirm seats 8-14 first (Left splits after 11; Right waits until 15).
    for seat_index in range(8, 15):
        res = api.client.post(f"/api/v1/groups/current/seats/{seat_index}/confirm")
        assert res.status_code == 200, res.text
        assert res.json()["group"]["id"] == str(group)

    # Confirm seat 15: Right splits, original board archives, Legend receives upgrade offer.
    final = api.client.post("/api/v1/groups/current/seats/15/confirm")
    assert final.status_code == 200, final.text
    assert final.json()["group"]["id"] == str(group)

    with Session(api.engine) as s:
        cg = s.get(CommunityGroup, group)
        assert cg is not None
        assert cg.status == "archived"

    offer = api.client.get("/api/v1/board-upgrades/pending").json()["offer"]
    assert offer is not None
    assert offer["target_board"]["level"]["code"] == "IGNITE"
    assert offer["target_board"]["name"] not in ("GENESIS Left", "GENESIS Right")
    accepted = api.client.post(
        f"/api/v1/board-upgrades/{offer['id']}/decision", json={"decision": "accept"}
    )
    assert accepted.status_code == 200, accepted.text
    board = api.client.get("/api/v1/groups/current").json()
    assert board["group"]["id"] == offer["target_board"]["id"]
    assert board["group"]["level"]["code"] == "IGNITE"
    assert board["my_seat_index"] in (1, 8)
    idx = board["my_seat_index"]
    assert board["seats"][idx - 1]["occupant"]["member_id"] == str(legend_id)


def test_filling_last_builder_on_already_confirmed_side_auto_splits(api: Api, db: Session) -> None:
    emails = _register_many(api, db, 14)  # legend + 6 left (seat 5 open) + 7 right
    seat_map = {
        1: emails[0],
        2: emails[1],
        4: emails[2],
        # seat 5 left open — the newcomer fills it via auto_seat
        8: emails[3],
        9: emails[4],
        10: emails[5],
        11: emails[6],
        3: emails[7],
        6: emails[8],
        7: emails[9],
        12: emails[10],
        13: emails[11],
        14: emails[12],
        15: emails[13],
    }
    group = make_board(db, seat_map)
    # Mark Left Sparks confirmed directly (Right stays pending so Right does NOT split).
    db.execute(
        update(GroupPosition)
        .where(GroupPosition.group_id == group, GroupPosition.seat_index.in_((8, 9, 10, 11)))
        .values(status="confirmed")
    )
    db.commit()
    before = _group_ids(db)

    from sqlalchemy import text

    db.execute(text("DELETE FROM rate_limit"))
    db.commit()
    left_guide_id = user_id(db, seat_map[2])
    register_and_verify(api, invitation_token=new_invitation(api, inviter=left_guide_id))

    with Session(api.engine) as s:
        cg = s.get(CommunityGroup, group)
        assert cg is not None
        assert cg.status == "active"
        assert cg.left_split_at is not None
        assert cg.right_split_at is None
        created = _new_groups(s, before)
        assert len(created) == 1
        assert created[0].name == "GENESIS Left"


def test_sweep_ready_boards_splits_any_ready_active_board(api: Api, db: Session) -> None:
    from app.modules.board.gifting import sweep_ready_boards

    emails = _register_many(api, db, 10)  # legend + 7 left + 2 right
    seat_map = {
        1: emails[0],
        2: emails[1],
        4: emails[2],
        5: emails[3],
        8: emails[4],
        9: emails[5],
        10: emails[6],
        11: emails[7],
        3: emails[8],
        6: emails[9],
    }
    group = make_board(db, seat_map)
    # Simulate a pre-existing ready side (bypassing routes).
    db.execute(
        update(GroupPosition)
        .where(GroupPosition.group_id == group, GroupPosition.seat_index.in_((8, 9, 10, 11)))
        .values(status="confirmed")
    )
    db.commit()
    before = _group_ids(db)

    # Other tests in the shared session DB (e.g. demo IGNITE Board 1) may also be ready.
    assert sweep_ready_boards(db) >= 1
    with Session(api.engine) as s:
        cg = s.get(CommunityGroup, group)
        assert cg is not None
        assert cg.status == "active"
        assert cg.left_split_at is not None
        created = [g for g in _new_groups(s, before) if g.name == "GENESIS Left"]
        assert len(created) == 1

    # Calling again is a no-op.
    assert sweep_ready_boards(db) == 0


def test_unsplit_side_board_view_keeps_split_side_visibly_intact(api: Api, db: Session) -> None:
    emails = _register_many(api, db, 12)  # legend + 7 left + 3 right + moderator
    seat_map = {
        1: emails[0],
        2: emails[1],
        4: emails[2],
        5: emails[3],
        8: emails[4],
        9: emails[5],
        10: emails[6],
        11: emails[7],
        3: emails[8],
        6: emails[9],
        12: emails[10],
    }
    group = make_board(db, seat_map)
    expected = {s: user_id(db, e) for s, e in seat_map.items()}

    make_moderator(api, db, emails[11])
    sign_in(api, {"email": emails[11], "password": PASSWORD})
    for s in (8, 9, 10, 11):
        _confirm_review(api, db, seat_map[s])

    # DB rows for Left are vacated, but Right's board view & public view keep them visible.
    sign_in(api, {"email": seat_map[3], "password": PASSWORD})
    view = api.client.get("/api/v1/groups/current").json()
    for left_seat in (2, 4, 5, 8, 9, 10, 11):
        sv = view["seats"][left_seat - 1]
        assert sv["status"] == "confirmed"
        assert sv["occupant"] is not None
        assert sv["occupant"]["member_id"] == str(expected[left_seat])

    pub = api.client.get(f"/api/v1/boards/{group}").json()
    assert pub["filled"] == 11
    assert pub["seats"][1]["status"] == "confirmed"
    assert pub["seats"][1]["occupant"]["member_id"] == str(expected[2])
    # Right's own open seats remain open.
    assert view["seats"][6]["occupant"] is None
    assert view["seats"][12]["occupant"] is None


def test_split_notification_goes_only_to_promoted_side(api: Api, db: Session) -> None:
    emails = _register_many(api, db, 11)  # legend + 7 left + 2 right + moderator
    seat_map = {
        1: emails[0],
        2: emails[1],
        4: emails[2],
        5: emails[3],
        8: emails[4],
        9: emails[5],
        10: emails[6],
        11: emails[7],
        3: emails[8],
        6: emails[9],
    }
    make_board(db, seat_map)

    make_moderator(api, db, emails[10])
    sign_in(api, {"email": emails[10], "password": PASSWORD})
    for s in (8, 9, 10, 11):
        _confirm_review(api, db, seat_map[s])

    def split_notes(email: str) -> list[dict[str, object]]:
        sign_in(api, {"email": email, "password": PASSWORD})
        items = api.client.get("/api/v1/notifications", params={"limit": 50}).json()["items"]
        return [n for n in items if n["event_type"] == "board.split"]

    # Every member on the promoted Left side gets an unread board.split notification.
    for left_seat in (2, 4, 5, 8, 9, 10, 11):
        notes = split_notes(seat_map[left_seat])
        assert len(notes) == 1
        assert notes[0]["read"] is False

    # Legend and unsplit Right side get ZERO board.split notifications.
    for untouched_seat in (1, 3, 6):
        assert split_notes(seat_map[untouched_seat]) == []


def test_upgrade_is_compulsory_and_decline_is_rejected(api: Api, db: Session) -> None:
    emails = _register_many(api, db, 16)
    seats = {i + 1: emails[i] for i in range(15)}
    group = make_board(db, seats)

    make_moderator(api, db, emails[15])
    sign_in(api, {"email": emails[15], "password": PASSWORD})
    res = api.client.post(f"/api/v1/groups/{group}/split")
    assert res.status_code == 200, res.text

    sign_in(api, {"email": emails[0], "password": PASSWORD})
    offer = api.client.get("/api/v1/board-upgrades/pending").json()["offer"]
    assert offer is not None

    refused = api.client.post(
        f"/api/v1/board-upgrades/{offer['id']}/decision", json={"decision": "decline"}
    )
    assert refused.status_code == 422


def test_four_confirmed_sparks_unlock_next_level_and_legend_stays_on_both_boards(
    api: Api, db: Session
) -> None:
    from app.db.models import Gift

    emails = _register_many(api, db, 16)  # 15 on GENESIS + 1 founding IGNITE Legend
    seat_map = {i + 1: emails[i] for i in range(15)}
    group = make_board(db, seat_map)
    ignite_id = make_board(db, {1: emails[15]}, level_code="IGNITE")
    before = _group_ids(db)
    legend_id = user_id(db, emails[0])
    ignite_legend_id = user_id(db, emails[15])

    with _isolate_level_boards(db, "IGNITE", keep_ids={ignite_id}):
        # Legend confirms Right's 4 Sparks (seats 12-15) -> Right splits at GENESIS -> IGNITE unlocked.
        sign_in(api, {"email": emails[0], "password": PASSWORD})
        for s in (12, 13, 14, 15):
            r = api.client.post(f"/api/v1/groups/{group}/seats/{s}/confirm")
            assert r.status_code == 200, r.text

        with Session(api.engine) as s:
            created = [g for g in _new_groups(s, before) if g.name == "GENESIS Right"]
            assert len(created) == 1
            genesis_lv = s.get(CommunityLevel, created[0].level_id)
            assert genesis_lv is not None
            assert genesis_lv.code == "GENESIS"
            genesis_right_id = created[0].id

        # Compulsory IGNITE offer targets the SEPARATE IGNITE board (never GENESIS Right).
        offer = api.client.get("/api/v1/board-upgrades/pending").json()["offer"]
        assert offer is not None
        assert offer["target_board"]["id"] == str(ignite_id)
        assert offer["target_board"]["id"] != str(genesis_right_id)
        assert offer["target_board"]["level"]["code"] == "IGNITE"

        accepted = api.client.post(
            f"/api/v1/board-upgrades/{offer['id']}/decision", json={"decision": "accept"}
        )
        assert accepted.status_code == 200, accepted.text

        # Legend is now active on BOTH GENESIS (seat 1) and the separate IGNITE board (pending Spark seat 8).
        my_boards = api.client.get("/api/v1/groups/mine").json()["items"]
        assert [(b["group"]["level"]["code"], b["role"]) for b in my_boards] == [
            ("GENESIS", "legend"),
            ("IGNITE", "spark"),
        ]
        assert seat_user(db, group, 1) == legend_id
        assert seat_user(db, ignite_id, 8) == legend_id
        assert seat_status(db, ignite_id, 8) == "pending"

        # Joining automatically created a pending Gift to the separate IGNITE board's Legend.
        with Session(api.engine) as s:
            gift = s.execute(
                select(Gift).where(Gift.group_id == ignite_id, Gift.giver_user_id == legend_id)
            ).scalar_one()
            assert gift.recipient_user_id == ignite_legend_id
            assert gift.status == "pending"

        # IGNITE Legend received an unread incoming gift notification.
        sign_in(api, {"email": emails[15], "password": PASSWORD})
        notes = api.client.get("/api/v1/notifications", params={"limit": 20}).json()["items"]
        gift_notes = [n for n in notes if n["event_type"] == "gift.pending" and not n["read"]]
        assert len(gift_notes) >= 1
        assert gift_notes[0]["params"]["group_id"] == str(ignite_id)

        # Confirming the gift flips the upgraded Legend's Spark seat on IGNITE to confirmed.
        # Because IGNITE has open Left inner seats (2, 4, 5), the member automatically slides
        # inward into Left Guide seat 2 and Spark seat 8 opens back up.
        assert api.client.post(f"/api/v1/gifts/{gift.id}/confirm").status_code == 200
        assert seat_user(db, ignite_id, 2) == legend_id
        assert seat_status(db, ignite_id, 2) == "confirmed"
        assert seat_user(db, ignite_id, 8) is None

        # Legend finishes confirming Left's 4 Sparks on GENESIS -> GENESIS archives & kicks Legend out.
        sign_in(api, {"email": emails[0], "password": PASSWORD})
        for s in (8, 9, 10, 11):
            r = api.client.post(f"/api/v1/groups/{group}/seats/{s}/confirm")
            assert r.status_code == 200, r.text

        with Session(api.engine) as s:
            cg = s.get(CommunityGroup, group)
            assert cg is not None
            assert cg.status == "archived"
            assert seat_user(s, group, 1) is None

        # Legend now holds only the separate IGNITE board.
        remaining = api.client.get("/api/v1/groups/mine").json()["items"]
        assert [b["group"]["id"] for b in remaining] == [str(ignite_id)]


def test_split_keeps_board_and_promoted_members_at_same_level(api: Api, db: Session) -> None:
    emails = _register_many(api, db, 12)  # legend + 7 right + 3 left + mod
    seat_map = {
        1: emails[0],
        3: emails[1],
        6: emails[2],
        7: emails[3],
        12: emails[4],
        13: emails[5],
        14: emails[6],
        15: emails[7],
        2: emails[8],
        4: emails[9],
        8: emails[10],
    }
    make_board(db, seat_map)
    before = _group_ids(db)
    make_moderator(api, db, emails[11])
    sign_in(api, {"email": emails[11], "password": PASSWORD})
    for s in (12, 13, 14, 15):
        _confirm_review(api, db, seat_map[s])

    with Session(api.engine) as s:
        created = [g for g in _new_groups(s, before) if g.name == "GENESIS Right"]
        assert len(created) == 1
        lv = s.get(CommunityLevel, created[0].level_id)
        assert lv is not None
        assert lv.code == "GENESIS"

    # Promoted members stay on GENESIS (they only move to IGNITE by joining a separate IGNITE board).
    for promoted_seat in (3, 6, 7, 12, 13, 14, 15):
        sign_in(api, {"email": seat_map[promoted_seat], "password": PASSWORD})
        journey = api.client.get("/api/v1/journey").json()["levels"]
        current = next(lv for lv in journey if lv["state"] == "current")
        assert current["code"] == "GENESIS"


def test_legend_unlocking_ignite_creates_separate_ignite_board_when_none_open(
    api: Api, db: Session
) -> None:
    from app.db.models import Gift

    emails = _register_many(api, db, 16)
    seat_map = {i + 1: emails[i] for i in range(15)}
    group = make_board(db, seat_map)
    legend_id = user_id(db, emails[0])
    admin_email = emails[15]
    db.execute(update(User).where(User.email == admin_email).values(role="administrator"))
    db.commit()
    before = _group_ids(db)

    with _isolate_level_boards(db, "IGNITE"):
        sign_in(api, {"email": emails[0], "password": PASSWORD})
        for s in (12, 13, 14, 15):
            assert api.client.post(f"/api/v1/groups/{group}/seats/{s}/confirm").status_code == 200

        with Session(api.engine) as s:
            created = _new_groups(s, before)
            right = [g for g in created if g.name == "GENESIS Right"]
            assert len(right) == 1
            right_lv = s.get(CommunityLevel, right[0].level_id)
            assert right_lv is not None
            assert right_lv.code == "GENESIS"

        offer = api.client.get("/api/v1/board-upgrades/pending").json()["offer"]
        assert offer is not None
        assert offer["target_board"]["level"]["code"] == "IGNITE"
        assert offer["target_board"]["name"].startswith("IGNITE Board ")
        ignite_id = uuid.UUID(offer["target_board"]["id"])
        assert ignite_id != right[0].id

        # Auto-created IGNITE board already has a confirmed System Legend at Seat 1.
        sys_legend_id = seat_user(db, ignite_id, 1)
        assert sys_legend_id is not None
        assert sys_legend_id != legend_id
        assert seat_status(db, ignite_id, 1) == "confirmed"

        res = api.client.post(
            f"/api/v1/board-upgrades/{offer['id']}/decision", json={"decision": "accept"}
        )
        assert res.status_code == 200, res.text
        # Upgrading Legend enters as pending Spark at Seat 8 with a pending gift to the System Legend.
        assert seat_user(db, ignite_id, 8) == legend_id
        assert seat_status(db, ignite_id, 8) == "pending"
        with Session(api.engine) as s:
            gift = s.execute(
                select(Gift).where(Gift.group_id == ignite_id, Gift.giver_user_id == legend_id)
            ).scalar_one()
            assert gift.recipient_user_id == sys_legend_id
            assert gift.status == "pending"
            gift_id = gift.id

        # Admin can edit the auto-created System Legend's credentials and confirm the Spark's gift.
        sign_in(api, {"email": admin_email, "password": PASSWORD})
        detail = api.client.get(f"/api/v1/admin/members/{sys_legend_id}")
        assert detail.status_code == 200, detail.text
        assert detail.json()["created_by_admin"] is True
        edited = api.client.patch(
            f"/api/v1/admin/members/{sys_legend_id}",
            json={
                "email": f"edited.ignite.{uuid.uuid4().hex[:6]}@example.test",
                "reason": "Customize auto-created Legend",
            },
        )
        assert edited.status_code == 200, edited.text
        confirmed = api.client.post(f"/api/v1/gifts/{gift_id}/confirm")
        assert confirmed.status_code == 200, confirmed.text
        assert seat_user(db, ignite_id, 2) == legend_id
        assert seat_status(db, ignite_id, 2) == "confirmed"

        # Clean up extra seat so migration downgrade round-trip stays clean.
        _vacate_user_seat(db, ignite_id, legend_id)


def test_multi_board_legend_inviting_newcomer_seats_them_on_genesis_not_ignite(
    api: Api, db: Session
) -> None:
    emails = _register_many(api, db, 14)  # seat 8 left open for the newcomer
    seat_map = {
        1: emails[0],
        2: emails[1],
        3: emails[2],
        4: emails[3],
        5: emails[4],
        6: emails[5],
        7: emails[6],
        # seat 8 intentionally open on GENESIS Left
        9: emails[7],
        10: emails[8],
        11: emails[9],
        12: emails[10],
        13: emails[11],
        14: emails[12],
        15: emails[13],
    }
    group = make_board(db, seat_map)
    legend_id = user_id(db, emails[0])

    # Right splits -> Legend joins IGNITE while keeping seat 1 on GENESIS.
    sign_in(api, {"email": emails[0], "password": PASSWORD})
    for s in (12, 13, 14, 15):
        assert api.client.post(f"/api/v1/groups/{group}/seats/{s}/confirm").status_code == 200
    offer = api.client.get("/api/v1/board-upgrades/pending").json()["offer"]
    assert offer is not None
    ignite_id = uuid.UUID(offer["target_board"]["id"])
    assert offer["target_board"]["level"]["code"] == "IGNITE"
    assert (
        api.client.post(
            f"/api/v1/board-upgrades/{offer['id']}/decision", json={"decision": "accept"}
        ).status_code
        == 200
    )

    # Now Legend invites a brand-new GENESIS member -> must land on GENESIS seat 8, NOT IGNITE.
    from sqlalchemy import text

    db.execute(text("DELETE FROM rate_limit"))
    db.commit()
    newcomer = register_and_verify(api, invitation_token=new_invitation(api, inviter=legend_id))
    newcomer_id = user_id(db, newcomer["email"])
    assert seat_user(db, group, 8) == newcomer_id
    for s_idx in (8, 9):
        assert seat_user(db, ignite_id, s_idx) != newcomer_id

    # Release the extra seat so migration downgrade round-trip stays clean.
    _vacate_user_seat(db, ignite_id, legend_id)


def test_upgrade_offer_has_24h_expiry_and_expired_offer_transfers_account_to_system(
    api: Api, db: Session
) -> None:
    from datetime import UTC, datetime, timedelta

    from app.db.models import BoardUpgradeOffer
    from app.modules.board.gifting import enforce_expired_upgrades

    emails = _register_many(api, db, 15)
    seat_map = {i + 1: emails[i] for i in range(15)}
    group = make_board(db, seat_map)
    legend_id = user_id(db, emails[0])

    sign_in(api, {"email": emails[0], "password": PASSWORD})
    for s in (12, 13, 14, 15):
        assert api.client.post(f"/api/v1/groups/{group}/seats/{s}/confirm").status_code == 200

    offer_json = api.client.get("/api/v1/board-upgrades/pending").json()["offer"]
    assert offer_json is not None
    assert offer_json["expires_at"] is not None
    expires_at = datetime.fromisoformat(offer_json["expires_at"])
    remaining = expires_at - datetime.now(UTC)
    assert timedelta(hours=23) < remaining <= timedelta(hours=24, minutes=1)

    # Simulate missing the 24-hour deadline -> system takes over the account.
    db.execute(
        update(BoardUpgradeOffer)
        .where(BoardUpgradeOffer.id == uuid.UUID(offer_json["id"]))
        .values(expires_at=datetime.now(UTC) - timedelta(minutes=1))
    )
    db.commit()

    assert enforce_expired_upgrades(db) == 1
    db.commit()

    with Session(api.engine) as s:
        offer = s.get(BoardUpgradeOffer, uuid.UUID(offer_json["id"]))
        assert offer is not None
        assert offer.status == "expired"
        legend = s.get(User, legend_id)
        assert legend is not None
        assert legend.account_status == "suspended"
        assert legend.system_owned_at is not None

    # Sessions were revoked; Legend can no longer access their account.
    assert api.client.get("/api/v1/me").status_code == 401


def test_auto_join_setting_automatically_joins_next_board_after_four_sparks(
    api: Api, db: Session
) -> None:
    from app.db.models import Gift

    emails = _register_many(api, db, 16)
    seat_map = {i + 1: emails[i] for i in range(15)}
    group = make_board(db, seat_map)
    ignite_id = make_board(db, {1: emails[15]}, level_code="IGNITE")
    before = _group_ids(db)
    legend_id = user_id(db, emails[0])

    with _isolate_level_boards(db, "IGNITE", keep_ids={ignite_id}):
        sign_in(api, {"email": emails[0], "password": PASSWORD})
        updated = api.client.patch("/api/v1/me", json={"auto_join_next_board": True})
        assert updated.status_code == 200, updated.text
        assert updated.json()["auto_join_next_board"] is True

        # Right's 4 Sparks confirm -> auto-join places Legend onto the SEPARATE IGNITE board immediately.
        for s in (12, 13, 14, 15):
            assert api.client.post(f"/api/v1/groups/{group}/seats/{s}/confirm").status_code == 200

        with Session(api.engine) as s:
            created = [g for g in _new_groups(s, before) if g.name == "GENESIS Right"]
            assert len(created) == 1
            assert created[0].id != ignite_id
            gift = s.execute(
                select(Gift).where(Gift.group_id == ignite_id, Gift.giver_user_id == legend_id)
            ).scalar_one()
            assert gift.status == "pending"

        assert api.client.get("/api/v1/board-upgrades/pending").json() == {"offer": None}
        assert seat_user(db, group, 1) == legend_id
        assert seat_user(db, ignite_id, 8) == legend_id
        assert seat_status(db, ignite_id, 8) == "pending"

        notes = api.client.get("/api/v1/notifications", params={"limit": 20}).json()["items"]
        auto_notes = [n for n in notes if n["event_type"] == "board.auto_joined" and not n["read"]]
        assert len(auto_notes) == 1
        assert auto_notes[0]["params"]["target_group_id"] == str(ignite_id)
        assert auto_notes[0]["params"]["gift_deadline_at"]

        # Clean up extra seat so migration downgrade round-trip stays clean.
        apply_assignment(
            db,
            group_id=ignite_id,
            seat_index=8,
            user_id=None,
            actor=None,
            approver=None,
            reason="test cleanup",
        )
        db.commit()


def test_enabling_auto_join_immediately_accepts_existing_pending_offer(
    api: Api, db: Session
) -> None:
    emails = _register_many(api, db, 15)
    seat_map = {i + 1: emails[i] for i in range(15)}
    group = make_board(db, seat_map)
    legend_id = user_id(db, emails[0])

    with _isolate_level_boards(db, "IGNITE"):
        sign_in(api, {"email": emails[0], "password": PASSWORD})
        for s in (12, 13, 14, 15):
            assert api.client.post(f"/api/v1/groups/{group}/seats/{s}/confirm").status_code == 200

        offer = api.client.get("/api/v1/board-upgrades/pending").json()["offer"]
        assert offer is not None
        assert offer["target_board"]["level"]["code"] == "IGNITE"
        ignite_id = uuid.UUID(offer["target_board"]["id"])

        try:
            # Turning on auto-join accepts the pending offer right away, seating at Spark seat 8.
            res = api.client.patch("/api/v1/me", json={"auto_join_next_board": True})
            assert res.status_code == 200, res.text
            assert api.client.get("/api/v1/board-upgrades/pending").json() == {"offer": None}
            sys_legend_id = seat_user(db, ignite_id, 1)
            assert sys_legend_id is not None
            assert sys_legend_id != legend_id
            assert seat_status(db, ignite_id, 1) == "confirmed"
            assert _seat_index_of(db, ignite_id, legend_id) == 8
        finally:
            # Clean up extra seat so migration downgrade round-trip stays clean.
            _vacate_user_seat(db, ignite_id, legend_id)


def test_auto_slide_fills_new_ignite_board_left_first_and_splits_after_7_joiners(
    api: Api, db: Session
) -> None:
    """On a brand-new IGNITE board (only seat 1 filled), joiners enter as Sparks, gift
    the Legend, and the first 3 slide inward (Guide 2, Builder 4, Builder 5). Joiners
    4-7 stay at Sparks 8-11, triggering an IGNITE Left split after 7 confirmed joiners."""
    from app.db.models import BoardUpgradeOffer

    emails = _register_many(api, db, 8)  # 1 founding IGNITE Legend + 7 joiners
    rooney = emails[0]
    rooney_id = user_id(db, rooney)
    joiners = emails[1:]
    ignite_id = make_board(db, {1: rooney}, level_code="IGNITE")
    before = _group_ids(db)

    # Create a separate ASCEND board isn't needed: auto-creation handles it.
    with _isolate_level_boards(db, "IGNITE", keep_ids={ignite_id}):
        for i, email in enumerate(joiners):
            j_id = user_id(db, email)
            # Seat joiner on Spark seat chosen by _pick_upgrade_seat via create_group/gift flow.
            from app.modules.board.gifting import (
                _pick_upgrade_seat,  # pyright: ignore[reportPrivateUsage]
                create_gift,
            )

            grp = db.get(CommunityGroup, ignite_id)
            assert grp is not None
            picked = _pick_upgrade_seat(db, grp)
            assert picked is not None
            seat_idx, is_founding = picked
            assert not is_founding
            expected_entry = (8, 8, 8, 8, 9, 10, 11)[i]
            assert seat_idx == expected_entry
            apply_assignment(
                db,
                group_id=ignite_id,
                seat_index=seat_idx,
                user_id=j_id,
                actor=None,
                approver=None,
                reason="test join",
            )
            gift = create_gift(db, group_id=ignite_id, giver_user_id=j_id, actor=j_id)
            db.commit()

            sign_in(api, {"email": rooney, "password": PASSWORD})
            res = api.client.post(f"/api/v1/gifts/{gift.id}/confirm")
            assert res.status_code == 200, res.text

            if i == 0:
                assert seat_user(db, ignite_id, 2) == j_id
                assert seat_user(db, ignite_id, 8) is None
            elif i == 1:
                assert seat_user(db, ignite_id, 4) == j_id
                assert seat_user(db, ignite_id, 8) is None
            elif i == 2:
                assert seat_user(db, ignite_id, 5) == j_id
                assert seat_user(db, ignite_id, 8) is None
            elif i == 3:
                assert seat_user(db, ignite_id, 8) == j_id

        with Session(api.engine) as s:
            cg = s.get(CommunityGroup, ignite_id)
            assert cg is not None
            assert cg.status == "active"
            assert cg.left_split_at is not None
            assert cg.right_split_at is None
            assert seat_user(s, ignite_id, 1) == rooney_id

            created = [g for g in _new_groups(s, before) if g.name == "IGNITE Left"]
            assert len(created) == 1
            left_board = created[0]
            lv = s.get(CommunityLevel, left_board.level_id)
            assert lv is not None
            assert lv.code == "IGNITE"
            # Joiner 1 (Guide 2) -> Legend (1), Joiners 2-3 -> Guides (2,3), Joiners 4-7 -> Builders (4-7)
            assert seat_user(s, left_board.id, 1) == user_id(s, joiners[0])
            assert seat_user(s, left_board.id, 2) == user_id(s, joiners[1])
            assert seat_user(s, left_board.id, 3) == user_id(s, joiners[2])
            assert seat_user(s, left_board.id, 4) == user_id(s, joiners[3])
            assert seat_user(s, left_board.id, 7) == user_id(s, joiners[6])

            # Rooney unlocked an ASCEND upgrade offer after gift #4.
            offer = s.execute(
                select(BoardUpgradeOffer).where(
                    BoardUpgradeOffer.user_id == rooney_id,
                    BoardUpgradeOffer.from_group_id == ignite_id,
                )
            ).scalar_one_or_none()
            assert offer is not None
            ascend_lv = s.get(CommunityLevel, offer.target_level_id)
            assert ascend_lv is not None
            assert ascend_lv.code == "ASCEND"


def test_direct_board_seat_confirm_syncs_pending_gift(api: Api, db: Session) -> None:
    from app.db.models import Gift, Notification

    legend = register_and_verify(api)
    spark = register_and_verify(api)
    group = make_board(db, {1: legend["email"], 8: spark["email"]})
    legend_id = user_id(db, legend["email"])

    sign_in(api, spark)
    gift = api.client.post("/api/v1/gifts", json={"group_id": str(group)}).json()
    assert gift["status"] == "pending"

    sign_in(api, legend)
    res = api.client.post(f"/api/v1/groups/{group}/seats/8/confirm")
    assert res.status_code == 200, res.text
    assert seat_status(db, group, 8) == "confirmed"

    with Session(api.engine) as s:
        row = s.get(Gift, uuid.UUID(gift["id"]))
        assert row is not None
        assert row.status == "confirmed"
        assert row.confirmed_by == legend_id
        unread_notes = list(
            s.execute(
                select(Notification).where(
                    Notification.user_id == legend_id,
                    Notification.event_type == "gift.pending",
                    Notification.read_at.is_(None),
                )
            ).scalars()
        )
        assert not any(
            isinstance(n.params, dict) and n.params.get("group_id") == str(group)
            for n in unread_notes
        )


def test_expired_pending_gift_after_24h_vacates_seat_and_takes_over_account_unless_disputed(
    api: Api, db: Session
) -> None:
    from datetime import UTC, datetime, timedelta

    from app.db.models import Gift
    from app.modules.board.gifting import enforce_expired_gifts

    legend = register_and_verify(api)
    spark_late = register_and_verify(api)
    spark_disputed = register_and_verify(api)
    group = make_board(db, {1: legend["email"], 8: spark_late["email"], 9: spark_disputed["email"]})
    late_id = user_id(db, spark_late["email"])
    disputed_id = user_id(db, spark_disputed["email"])

    sign_in(api, spark_late)
    late_gift = api.client.post("/api/v1/gifts", json={"group_id": str(group)}).json()
    sign_in(api, spark_disputed)
    disp_gift = api.client.post("/api/v1/gifts", json={"group_id": str(group)}).json()
    assert (
        api.client.post(
            f"/api/v1/gifts/{disp_gift['id']}/dispute", json={"reason": "Waiting on receipt"}
        ).status_code
        == 200
    )

    old_ts = datetime.now(UTC) - timedelta(hours=25)
    db.execute(
        update(Gift)
        .where(Gift.id.in_((uuid.UUID(late_gift["id"]), uuid.UUID(disp_gift["id"]))))
        .values(created_at=old_ts)
    )
    db.commit()

    assert enforce_expired_gifts(db) == 1
    db.commit()

    with Session(api.engine) as s:
        # Late non-disputed Spark: seat vacated, gift resolved, account system-owned.
        assert seat_user(s, group, 8) is None
        lg = s.get(Gift, uuid.UUID(late_gift["id"]))
        assert lg is not None
        assert lg.status == "resolved"
        late_user = s.get(User, late_id)
        assert late_user is not None
        assert late_user.account_status == "suspended"
        assert late_user.system_owned_at is not None

        # Disputed Spark: paused, NOT vacated, stays active.
        assert seat_user(s, group, 9) == disputed_id
        dg = s.get(Gift, uuid.UUID(disp_gift["id"]))
        assert dg is not None
        assert dg.status == "disputed"
        disp_user = s.get(User, disputed_id)
        assert disp_user is not None
        assert disp_user.account_status == "active"

    # Disputed Spark is still signed in and able to call /me; late Spark would get 401.
    assert api.client.get("/api/v1/me").status_code == 200


def test_staff_can_confirm_remaining_sparks_when_legend_is_system_owned(
    api: Api, db: Session
) -> None:
    from datetime import UTC, datetime, timedelta

    from app.db.models import BoardUpgradeOffer
    from app.modules.board.gifting import enforce_expired_upgrades

    emails = _register_many(api, db, 16)  # 15 board + 1 moderator
    seat_map = {i + 1: emails[i] for i in range(15)}
    group = make_board(db, seat_map)
    legend_id = user_id(db, emails[0])
    make_moderator(api, db, emails[15])

    # Confirm Right's 4 Sparks -> unlocks compulsory upgrade offer for Legend.
    sign_in(api, {"email": emails[0], "password": PASSWORD})
    for s in (12, 13, 14, 15):
        assert api.client.post(f"/api/v1/groups/{group}/seats/{s}/confirm").status_code == 200

    offer_json = api.client.get("/api/v1/board-upgrades/pending").json()["offer"]
    assert offer_json is not None

    # Expire the offer -> Legend becomes suspended/system-owned.
    db.execute(
        update(BoardUpgradeOffer)
        .where(BoardUpgradeOffer.id == uuid.UUID(offer_json["id"]))
        .values(expires_at=datetime.now(UTC) - timedelta(minutes=1))
    )
    db.commit()
    assert enforce_expired_upgrades(db) == 1
    db.commit()
    with Session(api.engine) as s:
        legend = s.get(User, legend_id)
        assert legend is not None
        assert legend.system_owned_at is not None

    # Moderator can now confirm the remaining 4 Sparks on the Left side so nobody is stranded.
    sign_in(api, {"email": emails[15], "password": PASSWORD})
    for s in (8, 9, 10, 11):
        res = api.client.post(f"/api/v1/groups/{group}/seats/{s}/confirm")
        assert res.status_code == 200, res.text

    with Session(api.engine) as s:
        cg = s.get(CommunityGroup, group)
        assert cg is not None
        assert cg.status == "archived"
        assert cg.left_split_at is not None
        assert cg.right_split_at is not None


def test_admin_creates_account_and_replaces_ignite_legend_moving_pioneer_to_spark(
    api: Api, db: Session
) -> None:
    from app.db.models import Gift, Notification

    admin = register_and_verify(api)
    rooney = register_and_verify(api)
    rooney_id = user_id(db, rooney["email"])
    db.execute(update(User).where(User.email == admin["email"]).values(role="administrator"))
    db.commit()
    ignite_id = make_board(db, {1: rooney["email"]}, level_code="IGNITE")

    sign_in(api, admin)
    suffix = uuid.uuid4().hex[:6]
    house_email = f"house-{suffix}@example.test"
    house_pass = "StrongHousePass!2026"
    created = api.client.post(
        "/api/v1/admin/members",
        json={
            "display_name": "RISE 20 House Legend",
            "username": f"house{suffix}",
            "email": house_email,
            "password": house_pass,
            "country": "CM",
            "phone": "+237 677 00 11 22",
            "legend_group_id": str(ignite_id),
            "displace_existing_legend": True,
            "reason": "Seed founding house Legend on IGNITE Board 1",
        },
    )
    assert created.status_code == 201, created.text
    house_id = uuid.UUID(created.json()["id"])
    assert created.json()["account_status"] == "active"
    assert created.json()["email_verified"] is True
    assert created.json()["level"]["code"] == "IGNITE"

    # Seat 1 is now the new House Legend (confirmed); Rooney moved to Spark seat 8 (pending).
    assert seat_user(db, ignite_id, 1) == house_id
    assert seat_status(db, ignite_id, 1) == "confirmed"
    assert seat_user(db, ignite_id, 8) == rooney_id
    assert seat_status(db, ignite_id, 8) == "pending"

    # Pending gift Rooney -> House Legend exists and House Legend got an unread notification.
    with Session(api.engine) as s:
        gift = s.execute(
            select(Gift).where(Gift.group_id == ignite_id, Gift.giver_user_id == rooney_id)
        ).scalar_one()
        assert gift.recipient_user_id == house_id
        assert gift.status == "pending"
        notes = list(
            s.execute(
                select(Notification).where(
                    Notification.user_id == house_id,
                    Notification.event_type == "gift.pending",
                    Notification.read_at.is_(None),
                )
            ).scalars()
        )
        assert len(notes) == 1

    # House Legend can sign in and confirm Rooney's gift -> Rooney slides to Left Guide seat 2!
    sign_in(api, {"email": house_email, "password": house_pass})
    res = api.client.post(f"/api/v1/gifts/{gift.id}/confirm")
    assert res.status_code == 200, res.text
    assert seat_user(db, ignite_id, 2) == rooney_id
    assert seat_status(db, ignite_id, 2) == "confirmed"
    assert seat_user(db, ignite_id, 8) is None


def test_admin_seats_existing_member_as_legend_and_non_admin_is_refused(
    api: Api, db: Session
) -> None:
    from app.db.models import Gift

    member = register_and_verify(api)
    moderator = register_and_verify(api)
    admin = register_and_verify(api)
    pioneer = register_and_verify(api)
    replacement = register_and_verify(api)
    make_moderator(api, db, moderator["email"])
    db.execute(update(User).where(User.email == admin["email"]).values(role="administrator"))
    db.commit()

    pioneer_id = user_id(db, pioneer["email"])
    replacement_id = user_id(db, replacement["email"])
    ignite_id = make_board(db, {1: pioneer["email"]}, level_code="IGNITE")

    payload = {
        "display_name": "Blocked",
        "username": f"blk{uuid.uuid4().hex[:6]}",
        "email": f"blk-{uuid.uuid4().hex[:6]}@example.test",
        "password": "StrongHousePass!2026",
        "reason": "Should be refused",
    }
    for caller in (member, moderator):
        sign_in(api, caller)
        assert api.client.post("/api/v1/admin/members", json=payload).status_code == 403
        assert (
            api.client.post(
                f"/api/v1/admin/groups/{ignite_id}/legend",
                json={"member_id": str(replacement_id), "reason": "Should be refused"},
            ).status_code
            == 403
        )

    sign_in(api, admin)
    res = api.client.post(
        f"/api/v1/admin/groups/{ignite_id}/legend",
        json={
            "member_id": str(replacement_id),
            "displace_existing_legend": True,
            "reason": "Assign founding Legend",
        },
    )
    assert res.status_code == 200, res.text
    assert seat_user(db, ignite_id, 1) == replacement_id
    assert seat_status(db, ignite_id, 1) == "confirmed"
    assert seat_user(db, ignite_id, 8) == pioneer_id
    assert seat_status(db, ignite_id, 8) == "pending"

    with Session(api.engine) as s:
        gift = s.execute(
            select(Gift).where(Gift.group_id == ignite_id, Gift.giver_user_id == pioneer_id)
        ).scalar_one()
        assert gift.recipient_user_id == replacement_id
        assert gift.status == "pending"


def test_admin_can_edit_credentials_only_for_admin_created_accounts(api: Api, db: Session) -> None:
    from app.db.models import AuditLog

    admin = register_and_verify(api)
    moderator = register_and_verify(api)
    self_registered = register_and_verify(api)
    make_moderator(api, db, moderator["email"])
    db.execute(update(User).where(User.email == admin["email"]).values(role="administrator"))
    db.commit()

    self_reg_id = user_id(db, self_registered["email"])
    tag = uuid.uuid4().hex[:6]
    orig_email = f"typo-{tag}@example.test"
    fixed_email = f"fixed-{tag}@example.test"
    orig_pass = "InitialHousePass!2026"
    fixed_pass = "UpdatedHousePass!2026"
    fixed_username = f"fixed{tag}"

    sign_in(api, admin)
    created = api.client.post(
        "/api/v1/admin/members",
        json={
            "display_name": "House Typo",
            "username": f"typo{tag}",
            "email": orig_email,
            "password": orig_pass,
            "country": "CM",
            "phone": "653359622",
            "whatsapp": "653359622",
            "reason": "Create house account",
        },
    )
    assert created.status_code == 201, created.text
    house_id = created.json()["id"]

    # Admin-created account reports created_by_admin=True.
    detail = api.client.get(f"/api/v1/admin/members/{house_id}")
    assert detail.status_code == 200, detail.text
    assert detail.json()["created_by_admin"] is True

    # Self-registered account reports created_by_admin=False and cannot be edited.
    self_detail = api.client.get(f"/api/v1/admin/members/{self_reg_id}")
    assert self_detail.status_code == 200, self_detail.text
    assert self_detail.json()["created_by_admin"] is False
    refused_self = api.client.patch(
        f"/api/v1/admin/members/{self_reg_id}",
        json={"display_name": "Nope", "reason": "Should be refused"},
    )
    assert refused_self.status_code == 403

    # Moderator cannot edit even an admin-created account.
    sign_in(api, moderator)
    refused_mod = api.client.patch(
        f"/api/v1/admin/members/{house_id}",
        json={"display_name": "Nope", "reason": "Moderator refused"},
    )
    assert refused_mod.status_code == 403

    # Admin edits credentials on the admin-created account.
    sign_in(api, admin)
    updated = api.client.patch(
        f"/api/v1/admin/members/{house_id}",
        json={
            "display_name": "House Fixed",
            "username": fixed_username,
            "email": fixed_email,
            "password": fixed_pass,
            "country": "CM",
            "phone": "653359699",
            "whatsapp": "653359699",
            "reason": "Fix email typo and rotate password",
        },
    )
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert body["display_name"] == "House Fixed"
    assert body["username"] == fixed_username
    assert body["email"] == fixed_email
    assert body["created_by_admin"] is True

    # Audit log stores changed field names only, never raw PII/password values.
    with Session(api.engine) as s:
        entry = s.execute(
            select(AuditLog).where(
                AuditLog.action == "member.credentials_updated",
                AuditLog.target_id == house_id,
            )
        ).scalar_one()
        meta_fields = entry.metadata_.get("fields", [])
        assert set(meta_fields) == {
            "display_name",
            "username",
            "email",
            "password",
            "phone",
            "whatsapp",
        }
        assert fixed_email not in str(entry.metadata_)
        assert fixed_pass not in str(entry.metadata_)

    # Old password fails; new email + new password signs in cleanly.
    old_login = api.client.post(
        "/api/v1/auth/login", json={"identifier": orig_email, "password": orig_pass}
    )
    assert old_login.status_code == 401
    new_login = api.client.post(
        "/api/v1/auth/login", json={"identifier": fixed_email, "password": fixed_pass}
    )
    assert new_login.status_code == 200, new_login.text


def test_spark_gifted_remind_alerts_legend_and_confirm_completes_everything(
    api: Api, db: Session
) -> None:
    from app.db.models import AuditLog, Gift, Notification

    legend = register_and_verify(api)
    spark = register_and_verify(api)
    bystander = register_and_verify(api)
    legend_id = user_id(db, legend["email"])
    spark_id = user_id(db, spark["email"])

    group_id = make_board(db, {1: legend["email"], 8: spark["email"]})
    # Ensure Spark's seat starts pending so gift confirmation completes it.
    db.execute(
        update(GroupPosition)
        .where(GroupPosition.group_id == group_id, GroupPosition.seat_index == 8)
        .values(status="pending")
    )
    db.commit()

    # Spark records gift -> Legend gets unread gift.pending notification with gift_id.
    sign_in(api, spark)
    created = api.client.post("/api/v1/gifts", json={"group_id": str(group_id)})
    assert created.status_code == 201, created.text
    gift_id = created.json()["id"]

    with Session(api.engine) as s:
        notes = list(
            s.execute(
                select(Notification).where(
                    Notification.user_id == legend_id,
                    Notification.event_type == "gift.pending",
                    Notification.read_at.is_(None),
                )
            ).scalars()
        )
        assert len(notes) == 1
        assert notes[0].params.get("gift_id") == gift_id
        first_note_id = notes[0].id

    # Bystander cannot remind for someone else's gift.
    sign_in(api, bystander)
    assert api.client.post(f"/api/v1/gifts/{gift_id}/remind").status_code == 403

    # Spark clicks Gifted again -> old unread note marked read, fresh unread alert sent.
    sign_in(api, spark)
    reminded = api.client.post(f"/api/v1/gifts/{gift_id}/remind")
    assert reminded.status_code == 200, reminded.text

    with Session(api.engine) as s:
        first_note = s.get(Notification, first_note_id)
        assert first_note is not None
        assert first_note.read_at is not None
        unread = list(
            s.execute(
                select(Notification).where(
                    Notification.user_id == legend_id,
                    Notification.event_type == "gift.pending",
                    Notification.read_at.is_(None),
                )
            ).scalars()
        )
        assert len(unread) == 1
        assert unread[0].id != first_note_id
        assert unread[0].params.get("gift_id") == gift_id
        audit_row = s.execute(
            select(AuditLog).where(AuditLog.action == "gift.remind", AuditLog.target_id == gift_id)
        ).scalar_one()
        assert audit_row.actor_user_id == spark_id

    # Legend confirms gift -> gift confirmed, seat confirmed, notification marked read.
    sign_in(api, legend)
    confirmed = api.client.post(f"/api/v1/gifts/{gift_id}/confirm")
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "confirmed"
    assert seat_status(db, group_id, 8) == "confirmed"

    with Session(api.engine) as s:
        gift_row = s.get(Gift, uuid.UUID(gift_id))
        assert gift_row is not None
        assert gift_row.status == "confirmed"
        still_unread = list(
            s.execute(
                select(Notification).where(
                    Notification.user_id == legend_id,
                    Notification.event_type == "gift.pending",
                    Notification.read_at.is_(None),
                )
            ).scalars()
        )
        assert still_unread == []

    # Subsequent remind after confirmation is refused.
    sign_in(api, spark)
    assert api.client.post(f"/api/v1/gifts/{gift_id}/remind").status_code == 409


def test_auto_created_system_legend_is_editable_and_exempt_from_takeover(
    api: Api, db: Session
) -> None:
    from datetime import UTC, datetime, timedelta

    from app.db.models import BoardUpgradeOffer, Notification
    from app.modules.board.gifting import enforce_expired_upgrades

    emails = _register_many(api, db, 16)
    seat_map = {i + 1: emails[i] for i in range(15)}
    group = make_board(db, seat_map)
    admin_email = emails[15]
    admin_id = user_id(db, admin_email)
    db.execute(update(User).where(User.id == admin_id).values(role="administrator"))
    db.commit()

    with _isolate_level_boards(db, "IGNITE"):
        sign_in(api, {"email": emails[0], "password": PASSWORD})
        for s in (12, 13, 14, 15):
            assert api.client.post(f"/api/v1/groups/{group}/seats/{s}/confirm").status_code == 200

        offer = api.client.get("/api/v1/board-upgrades/pending").json()["offer"]
        assert offer is not None
        ignite_id = uuid.UUID(offer["target_board"]["id"])
        sys_legend_id = seat_user(db, ignite_id, 1)
        assert sys_legend_id is not None

        # Active admin was notified about the auto-created System Legend.
        with Session(api.engine) as s:
            notes = list(
                s.execute(
                    select(Notification).where(
                        Notification.user_id == admin_id,
                        Notification.event_type == "admin.system_legend_created",
                    )
                ).scalars()
            )
            matching = [n for n in notes if n.params.get("group_id") == str(ignite_id)]
            assert len(matching) == 1
            assert matching[0].params.get("member_id") == str(sys_legend_id)

            # An expired upgrade offer targeting the System Legend never suspends it.
            ascend_lv = s.execute(
                select(CommunityLevel).where(CommunityLevel.code == "ASCEND")
            ).scalar_one()
            fake_offer = BoardUpgradeOffer(
                user_id=sys_legend_id,
                from_group_id=ignite_id,
                target_group_id=ignite_id,
                target_level_id=ascend_lv.id,
                status="pending",
                expires_at=datetime.now(UTC) - timedelta(minutes=1),
            )
            s.add(fake_offer)
            s.commit()
            assert enforce_expired_upgrades(s) == 1
            s.commit()
            sys_user = s.get(User, sys_legend_id)
            assert sys_user is not None
            assert sys_user.account_status == "active"
            assert sys_user.system_owned_at is None

        # Admin sees the System Legend flagged in /admin/members and can edit its login credentials.
        sign_in(api, {"email": admin_email, "password": PASSWORD})
        listing = api.client.get("/api/v1/admin/members", params={"limit": 100})
        assert listing.status_code == 200, listing.text
        row = next(r for r in listing.json()["items"] if r["id"] == str(sys_legend_id))
        assert row["created_by_admin"] is True

        new_email = f"sys.legend.{uuid.uuid4().hex[:6]}@example.test"
        new_pass = "CustomSystemLegend!2026"
        updated = api.client.patch(
            f"/api/v1/admin/members/{sys_legend_id}",
            json={
                "email": new_email,
                "password": new_pass,
                "reason": "Assign operator credentials",
            },
        )
        assert updated.status_code == 200, updated.text

        login = api.client.post(
            "/api/v1/auth/login", json={"identifier": new_email, "password": new_pass}
        )
        assert login.status_code == 200, login.text


def test_ascend_first_gift_goes_to_system_then_legend_and_unlocks_summit_after_fifth_spark(
    api: Api, db: Session
) -> None:
    from app.db.models import Gift, Notification

    # 1 real Legend + 2 Guides + 4 Builders + 5 Sparks + 1 Admin
    emails = _register_many(api, db, 13)
    legend_email = emails[0]
    admin_email = emails[12]
    admin_id = user_id(db, admin_email)
    legend_id = user_id(db, legend_email)
    db.execute(update(User).where(User.id == admin_id).values(role="administrator"))
    db.commit()

    seat_map = {
        1: legend_email,
        2: emails[1],
        3: emails[2],
        4: emails[3],
        5: emails[4],
        6: emails[5],
        7: emails[6],
        8: emails[7],  # Spark #1 -> pays RISE 20 System
        9: emails[8],  # Spark #2 -> pays real Legend (even while Gift #1 pending)
        10: emails[9],  # Spark #3 -> pays real Legend
        11: emails[10],  # Spark #4 -> pays real Legend
        12: emails[11],  # Spark #5 -> pays real Legend (unlocks SUMMIT!)
    }
    ascend_id = make_board(db, seat_map, level_code="ASCEND")
    # Mark all 5 Sparks pending so confirmation drives progression.
    db.execute(
        update(GroupPosition)
        .where(
            GroupPosition.group_id == ascend_id, GroupPosition.seat_index.in_((8, 9, 10, 11, 12))
        )
        .values(status="pending")
    )
    db.commit()

    # Before Gift #1 is confirmed, Spark #1 sees RISE 20 System on Seat 1 and can view its card.
    sign_in(api, {"email": emails[7], "password": PASSWORD})
    view1 = api.client.get(f"/api/v1/groups/{ascend_id}").json()
    assert view1["system_recipient"] is not None
    assert view1["system_recipient"]["status"] == "open"
    collector_id = view1["system_recipient"]["collector"]["member_id"]
    assert view1["seats"][0]["occupant"]["member_id"] == collector_id
    collector_card = api.client.get(f"/api/v1/members/{collector_id}/public-profile")
    assert collector_card.status_code == 200, collector_card.text

    # Spark #1 records Gift #1 -> routed to RISE 20 System, notifies active admins.
    g1 = api.client.post("/api/v1/gifts", json={"group_id": str(ascend_id)})
    assert g1.status_code == 201, g1.text
    g1_id = g1.json()["id"]
    assert g1.json()["recipient"]["member_id"] == collector_id
    assert g1.json()["recipient"]["member_id"] != str(legend_id)

    with Session(api.engine) as s:
        admin_notes = list(
            s.execute(
                select(Notification).where(
                    Notification.user_id == admin_id,
                    Notification.event_type == "gift.pending",
                    Notification.read_at.is_(None),
                )
            ).scalars()
        )
        assert any(n.params.get("gift_id") == g1_id for n in admin_notes)

    # Spark #2 records Gift #2 while Gift #1 is STILL pending -> goes directly to the real Legend!
    sign_in(api, {"email": emails[8], "password": PASSWORD})
    view2 = api.client.get(f"/api/v1/groups/{ascend_id}").json()
    assert view2["seats"][0]["occupant"]["member_id"] == str(legend_id)
    g2 = api.client.post("/api/v1/gifts", json={"group_id": str(ascend_id)})
    assert g2.status_code == 201, g2.text
    g2_id = g2.json()["id"]
    assert g2.json()["recipient"]["member_id"] == str(legend_id)

    # Real Legend CANNOT confirm Gift #1 (neither via gift endpoint nor board seat endpoint).
    sign_in(api, {"email": legend_email, "password": PASSWORD})
    assert api.client.post(f"/api/v1/gifts/{g1_id}/confirm").status_code == 403
    assert api.client.post(f"/api/v1/groups/{ascend_id}/seats/8/confirm").status_code == 403

    # Admin confirms Gift #1 -> RISE 20 System disappears and Seat 1 shows the real Legend.
    sign_in(api, {"email": admin_email, "password": PASSWORD})
    c1 = api.client.post(f"/api/v1/gifts/{g1_id}/confirm")
    assert c1.status_code == 200, c1.text
    assert seat_status(db, ascend_id, 8) == "confirmed"

    sign_in(api, {"email": emails[7], "password": PASSWORD})
    after_view = api.client.get(f"/api/v1/groups/{ascend_id}").json()
    assert after_view["system_recipient"] is None
    assert after_view["seats"][0]["occupant"]["member_id"] == str(legend_id)

    # Sparks #3, #4, #5 record gifts -> all routed to the real Legend.
    legend_gift_ids = [g2_id]
    for sp_email in (emails[9], emails[10], emails[11]):
        sign_in(api, {"email": sp_email, "password": PASSWORD})
        gx = api.client.post("/api/v1/gifts", json={"group_id": str(ascend_id)})
        assert gx.status_code == 201, gx.text
        assert gx.json()["recipient"]["member_id"] == str(legend_id)
        legend_gift_ids.append(gx.json()["id"])

    # Confirming the first 3 Legend gifts (4 total Sparks) does NOT unlock SUMMIT yet.
    sign_in(api, {"email": legend_email, "password": PASSWORD})
    for gid in legend_gift_ids[:3]:
        assert api.client.post(f"/api/v1/gifts/{gid}/confirm").status_code == 200
    assert api.client.get("/api/v1/board-upgrades/pending").json() == {"offer": None}

    # Confirming the 4th Legend gift (5th total Spark) unlocks SUMMIT with a 24h countdown!
    assert api.client.post(f"/api/v1/gifts/{legend_gift_ids[3]}/confirm").status_code == 200
    offer = api.client.get("/api/v1/board-upgrades/pending").json()["offer"]
    assert offer is not None
    assert offer["target_board"]["level"]["code"] == "SUMMIT"
    assert offer["expires_at"] is not None

    with Session(api.engine) as s:
        confirmed_to_system = (
            s.execute(
                select(Gift).where(
                    Gift.group_id == ascend_id,
                    Gift.recipient_user_id == uuid.UUID(collector_id),
                    Gift.status == "confirmed",
                )
            )
            .scalars()
            .all()
        )
        assert len(confirmed_to_system) == 1
