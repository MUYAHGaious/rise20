"""Demo mode for test servers: fictional accounts only, and nothing at all when it is off."""

from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings
from app.db.models import (
    AccountClosureRequest,
    AssignmentProposal,
    CommunityGroup,
    Report,
    SupportRequest,
    User,
)
from app.seed import DEMO_ACCOUNTS, seed
from tests.conftest import Api
from tests.helpers import register_and_verify

pytestmark = pytest.mark.db


@pytest.fixture
def demo_on() -> Iterator[None]:
    settings = get_settings()
    settings.demo_mode = True
    try:
        yield
    finally:
        settings.demo_mode = False


@pytest.fixture
def seeded(app_engine: Engine) -> None:
    with sessionmaker(bind=app_engine, expire_on_commit=False)() as db:
        if db.execute(select(User).where(User.email == "prisca@example.test")).first() is None:
            seed(db)


def test_demo_is_invisible_when_off(api: Api) -> None:
    info = api.client.get("/api/v1/demo").json()
    assert info == {"enabled": False, "accounts": []}
    refused = api.client.post("/api/v1/demo/sign-in", json={"email": "prisca@example.test"})
    assert refused.status_code == 404


@pytest.mark.usefixtures("demo_on", "seeded")
def test_demo_lists_accounts_and_signs_in_without_a_password(api: Api) -> None:
    info = api.client.get("/api/v1/demo").json()
    assert info["enabled"] is True
    assert [a["email"] for a in info["accounts"]] == [e for e, _, _, _ in DEMO_ACCOUNTS]

    signed = api.client.post("/api/v1/demo/sign-in", json={"email": "admin2@example.test"})
    assert signed.status_code == 200, signed.text
    assert signed.json()["user"]["role"] == "administrator"
    assert api.client.get("/api/v1/admin/overview").status_code == 200


@pytest.mark.usefixtures("demo_on", "seeded")
def test_demo_never_signs_in_to_a_real_account(api: Api) -> None:
    real = register_and_verify(api)
    refused = api.client.post("/api/v1/demo/sign-in", json={"email": real["email"]})
    assert refused.status_code == 404
    assert api.client.get("/api/v1/me").status_code == 401


@pytest.mark.usefixtures("seeded")
def test_demo_data_fills_every_queue(app_engine: Engine) -> None:
    with Session(app_engine) as db:

        def count(model: type) -> int:
            return db.execute(select(func.count()).select_from(model)).scalar_one()

        names = set(db.execute(select(CommunityGroup.name)).scalars())
        assert {"GENESIS Board 1", "GENESIS Board 2", "IGNITE Board 1"} <= names
        assert count(AssignmentProposal) >= 1
        assert count(Report) >= 2
        assert count(SupportRequest) >= 2
        assert count(AccountClosureRequest) >= 1
        pending = db.execute(select(User).where(User.email == "nadia@example.test")).scalar_one()
        assert pending.account_status == "pending_verification"
