"""The first migration: schema, reference data and database-level safeguards."""

import uuid

import pytest
from alembic import command
from sqlalchemy import Connection, Engine, create_engine, text
from sqlalchemy.exc import DBAPIError, IntegrityError

from app.domain.board import all_seats
from tests.conftest import Database, alembic_config

pytestmark = pytest.mark.db


def _user(conn: Connection, name: str) -> uuid.UUID:
    return conn.execute(
        text(
            "INSERT INTO users (username, display_name, email, country, password_hash) "
            "VALUES (:u, :d, :e, 'CM', 'x') RETURNING id"
        ),
        {"u": name, "d": name.title(), "e": f"{name}@example.test"},
    ).scalar_one()


def _group(conn: Connection) -> uuid.UUID:
    return conn.execute(
        text("INSERT INTO community_group (level_id, name) VALUES (1, 'Test board') RETURNING id")
    ).scalar_one()


def test_levels_are_seeded_in_order(app_engine: Engine) -> None:
    with app_engine.connect() as conn:
        rows = conn.execute(text("SELECT code FROM community_level ORDER BY sort_order")).all()
    assert [r.code for r in rows] == ["GENESIS", "IGNITE", "ASCEND", "SUMMIT", "APEX"]


def test_review_types_are_seeded(app_engine: Engine) -> None:
    with app_engine.connect() as conn:
        names = conn.execute(text("SELECT name FROM review_type ORDER BY id")).scalars().all()
    assert names == ["Member welcomed", "Profile reviewed"]


def test_new_users_start_private_and_unverified(app_engine: Engine) -> None:
    with app_engine.begin() as conn:
        user_id = _user(conn, "privacy_default")
        status = conn.execute(
            text("SELECT account_status, role FROM users WHERE id = :id"), {"id": user_id}
        ).one()
        conn.execute(text("INSERT INTO profile_privacy (user_id) VALUES (:id)"), {"id": user_id})
        privacy = conn.execute(
            text(
                "SELECT phone_visibility, whatsapp_visibility, email_visibility, "
                "country_visibility, directory_listed FROM profile_privacy WHERE user_id = :id"
            ),
            {"id": user_id},
        ).one()
    assert tuple(status) == ("pending_verification", "member")
    assert tuple(privacy) == ("private", "private", "private", "private", False)


def test_emails_and_usernames_are_unique_ignoring_case(app_engine: Engine) -> None:
    with app_engine.begin() as conn:
        _user(conn, "casecheck")
    with pytest.raises(IntegrityError), app_engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO users (username, display_name, email, country, password_hash) "
                "VALUES ('CaseCheck', 'Other', 'other@example.test', 'CM', 'x')"
            )
        )


def test_seat_role_and_branch_match_the_domain_rule(app_engine: Engine) -> None:
    with app_engine.begin() as conn:
        group_id = _group(conn)
        for s in all_seats():
            conn.execute(
                text("INSERT INTO group_position (group_id, seat_index) VALUES (:g, :i)"),
                {"g": group_id, "i": s.index},
            )
        rows = conn.execute(
            text(
                "SELECT seat_index, role_code, branch FROM group_position "
                "WHERE group_id = :g ORDER BY seat_index"
            ),
            {"g": group_id},
        ).all()
    assert [(r.seat_index, r.role_code, r.branch) for r in rows] == [
        (s.index, s.role, s.branch) for s in all_seats()
    ]


@pytest.mark.parametrize("bad_index", [0, 16])
def test_seat_index_outside_board_is_rejected(app_engine: Engine, bad_index: int) -> None:
    with app_engine.begin() as conn:
        group_id = _group(conn)
    with pytest.raises(IntegrityError), app_engine.begin() as conn:
        conn.execute(
            text("INSERT INTO group_position (group_id, seat_index) VALUES (:g, :i)"),
            {"g": group_id, "i": bad_index},
        )


def test_a_member_cannot_hold_two_seats(app_engine: Engine) -> None:
    with app_engine.begin() as conn:
        user_id = _user(conn, "one_seat")
        first, second = _group(conn), _group(conn)
        conn.execute(
            text(
                "INSERT INTO group_position (group_id, seat_index, user_id, status) "
                "VALUES (:g, 8, :u, 'pending')"
            ),
            {"g": first, "u": user_id},
        )
        # Holding a seat on a different board is allowed (multi-board progression).
        conn.execute(
            text(
                "INSERT INTO group_position (group_id, seat_index, user_id, status) "
                "VALUES (:g, 9, :u, 'pending')"
            ),
            {"g": second, "u": user_id},
        )
    # Two seats on the SAME board remain rejected.
    with pytest.raises(IntegrityError), app_engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO group_position (group_id, seat_index, user_id, status) "
                "VALUES (:g, 9, :u, 'pending')"
            ),
            {"g": first, "u": user_id},
        )
    # Clean up the second-board seat so the downgrade round-trip test can recreate 0001's index.
    with app_engine.begin() as conn:
        conn.execute(
            text("DELETE FROM group_position WHERE group_id = :g AND seat_index = 9"),
            {"g": second},
        )


def test_an_occupied_seat_cannot_be_marked_open(app_engine: Engine) -> None:
    with app_engine.begin() as conn:
        user_id = _user(conn, "open_check")
        group_id = _group(conn)
    with pytest.raises(IntegrityError), app_engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO group_position (group_id, seat_index, user_id, status) "
                "VALUES (:g, 4, :u, 'open')"
            ),
            {"g": group_id, "u": user_id},
        )


def test_nobody_decides_their_own_review(app_engine: Engine) -> None:
    with app_engine.begin() as conn:
        user_id = _user(conn, "self_review")
        group_id = _group(conn)
    with pytest.raises(IntegrityError), app_engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO status_review "
                "(group_id, seat_index, subject_user_id, review_type_id, status, decided_by, "
                "decided_at) VALUES (:g, 8, :u, 1, 'confirmed', :u, now())"
            ),
            {"g": group_id, "u": user_id},
        )


def test_a_proposal_needs_a_second_person(app_engine: Engine) -> None:
    with app_engine.begin() as conn:
        admin = _user(conn, "proposer")
        group_id = _group(conn)
    with pytest.raises(IntegrityError), app_engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO assignment_proposal "
                "(group_id, seat_index, action, user_id, reason, proposed_by, status, "
                "reviewed_by, reviewed_at) "
                "VALUES (:g, 8, 'assign', :a, 'test', :a, 'applied', :a, now())"
            ),
            {"g": group_id, "a": admin},
        )


def test_audit_rows_form_a_verifiable_hash_chain(app_engine: Engine) -> None:
    with app_engine.begin() as conn:
        actor = _user(conn, "auditor")
        for action in ("member.suspend", "member.reactivate"):
            conn.execute(
                text(
                    "INSERT INTO audit_log (actor_user_id, action, target_type, target_id, reason) "
                    "VALUES (:a, :act, 'user', :a, 'test reason')"
                ),
                {"a": actor, "act": action},
            )
        rows = conn.execute(
            text("SELECT seq, prev_hash, hash FROM audit_log ORDER BY seq DESC LIMIT 2")
        ).all()
        broken = conn.execute(text("SELECT verify_audit_chain()")).scalar_one()
    latest, previous = rows
    assert latest.seq == previous.seq + 1
    assert latest.prev_hash == previous.hash
    assert len(latest.hash) == 32
    assert broken is None


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE audit_log SET reason = 'changed'",
        "DELETE FROM audit_log",
        "TRUNCATE audit_log",
    ],
)
def test_the_app_cannot_change_or_remove_audit_rows(app_engine: Engine, statement: str) -> None:
    with app_engine.begin() as conn:
        conn.execute(
            text("INSERT INTO audit_log (action, target_type, reason) VALUES ('x', 'system', 'r')")
        )
    with pytest.raises(DBAPIError), app_engine.begin() as conn:
        conn.execute(text(statement))


def test_even_the_owner_cannot_rewrite_audit_rows(database: Database) -> None:
    engine = create_engine(database.owner_url)
    try:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO audit_log (action, target_type, reason) "
                    "VALUES ('y', 'system', 'r')"
                )
            )
        with pytest.raises(DBAPIError), engine.begin() as conn:
            conn.execute(text("UPDATE audit_log SET reason = 'changed'"))
    finally:
        engine.dispose()


def test_tampering_is_detected(database: Database) -> None:
    """Someone with superuser access can switch the guard off; the chain still exposes the edit."""
    engine = create_engine(database.superuser_app_db_url)
    try:
        with engine.connect() as conn:
            trans = conn.begin()
            conn.execute(
                text(
                    "INSERT INTO audit_log (action, target_type, reason) "
                    "VALUES ('z', 'system', 'r')"
                )
            )
            first = conn.execute(text("SELECT min(seq) FROM audit_log")).scalar_one()
            conn.execute(text("ALTER TABLE audit_log DISABLE TRIGGER audit_log_immutable"))
            conn.execute(
                text("UPDATE audit_log SET reason = 'forged' WHERE seq = :s"), {"s": first}
            )
            broken = conn.execute(text("SELECT verify_audit_chain()")).scalar_one()
            trans.rollback()
    finally:
        engine.dispose()
    assert broken == first


def test_downgrade_and_upgrade_round_trip(database: Database) -> None:
    config = alembic_config(database.owner_url)
    command.downgrade(config, "base")
    command.upgrade(config, "head")
