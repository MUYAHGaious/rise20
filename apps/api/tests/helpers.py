"""Shared steps for API tests."""

import secrets
from typing import Any

from tests.conftest import Api

PASSWORD = "correct horse battery"


def new_identity() -> dict[str, str]:
    tag = secrets.token_hex(4)
    return {
        "display_name": f"Test Member {tag}",
        "username": f"member_{tag}",
        "email": f"member.{tag}@example.test",
        "country": "CM",
        "password": PASSWORD,
    }


def register(api: Api, **overrides: Any) -> dict[str, str]:
    body = new_identity() | overrides
    response = api.client.post("/api/v1/auth/register", json=body)
    assert response.status_code == 202, response.text
    return body


def register_and_verify(api: Api, **overrides: Any) -> dict[str, str]:
    body = register(api, **overrides)
    token = api.link_token(body["email"])
    response = api.client.post("/api/v1/auth/verify-email", json={"token": token})
    assert response.status_code == 200, response.text
    return body


def sign_in(api: Api, identity: dict[str, str]) -> dict[str, Any]:
    response = api.client.post(
        "/api/v1/auth/login",
        json={"identifier": identity["email"], "password": identity["password"]},
    )
    assert response.status_code == 200, response.text
    return response.json()
