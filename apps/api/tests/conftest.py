"""Shared fixtures.

Database tests start one throwaway PostgreSQL 18 container per test session,
create the two roles the app uses (an owner that runs migrations and a
non-owner `rise20_app` the API connects as), and migrate to head.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import TYPE_CHECKING

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, text
from testcontainers.community.postgres import PostgresContainer

from app.db.roles import APP_ROLE, OWNER_ROLE

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

    from app.mail.sender import MemoryMailer

OWNER_PASSWORD = "owner-test-password"
APP_PASSWORD = "app-test-password"


@dataclass(frozen=True)
class Database:
    superuser_app_db_url: str
    """Superuser connected to the app database; only for tests that simulate tampering."""
    owner_url: str
    app_url: str


def _url(container: PostgresContainer, user: str, password: str, dbname: str) -> str:
    host = container.get_container_host_ip()
    port = container.get_exposed_port(5432)
    return f"postgresql+psycopg://{user}:{password}@{host}:{port}/{dbname}"


def alembic_config(owner_url: str) -> Config:
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", owner_url.replace("%", "%%"))
    return config


@pytest.fixture(scope="session")
def database() -> Iterator[Database]:
    with PostgresContainer("postgres:18", driver="psycopg") as container:
        superuser_url = _url(container, container.username, container.password, container.dbname)
        admin = create_engine(superuser_url, isolation_level="AUTOCOMMIT")
        with admin.connect() as conn:
            conn.execute(text(f"CREATE ROLE {OWNER_ROLE} LOGIN PASSWORD '{OWNER_PASSWORD}'"))
            conn.execute(text(f"CREATE ROLE {APP_ROLE} LOGIN PASSWORD '{APP_PASSWORD}'"))
            conn.execute(text(f"CREATE DATABASE rise20 OWNER {OWNER_ROLE}"))
        admin.dispose()

        owner_url = _url(container, OWNER_ROLE, OWNER_PASSWORD, "rise20")
        command.upgrade(alembic_config(owner_url), "head")
        yield Database(
            superuser_app_db_url=_url(container, container.username, container.password, "rise20"),
            owner_url=owner_url,
            app_url=_url(container, APP_ROLE, APP_PASSWORD, "rise20"),
        )


@pytest.fixture
def app_engine(database: Database) -> Iterator[Engine]:
    engine = create_engine(database.app_url)
    yield engine
    engine.dispose()


# ---------------------------------------------------------------- API client


@dataclass
class Api:
    """A test client for the API with its own mail outbox and network address."""

    client: TestClient
    outbox: MemoryMailer
    engine: Engine

    def link_token(self, to: str) -> str:
        """The token from the newest email sent to `to`."""
        mail = next(m for m in reversed(self.outbox.outbox) if m.to == to)
        return mail.text.split("token=", 1)[1].split()[0]


@pytest.fixture
def api(database: Database) -> Iterator[Api]:
    import secrets

    from fastapi.testclient import TestClient
    from sqlalchemy.orm import sessionmaker

    from app.db.session import get_db
    from app.mail.sender import MemoryMailer, get_mailer
    from app.main import create_app

    engine = create_engine(database.app_url)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    outbox = MemoryMailer()

    def _db() -> Iterator[object]:
        with factory() as session:
            yield session

    from app.config import get_settings

    get_settings().trusted_proxies = ["testclient"]  # the test client's peer name
    get_settings().environment = "test"  # no background email loop
    get_settings().public_origin = "https://localhost"  # matches the client's Origin header
    app = create_app()
    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_mailer] = lambda: outbox
    # Each test gets its own address, so rate limits from other tests never interfere.
    ip = f"10.{secrets.randbelow(250)}.{secrets.randbelow(250)}.{secrets.randbelow(250) + 1}"
    with TestClient(
        app,
        base_url="https://localhost",
        headers={"Origin": "https://localhost", "X-Forwarded-For": ip},
    ) as client:
        yield Api(client=client, outbox=outbox, engine=engine)
    engine.dispose()
