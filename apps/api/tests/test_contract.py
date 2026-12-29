"""The API contract (docs/api/openapi.yaml) the website and a future mobile app build on."""

import re
from collections import Counter
from pathlib import Path
from typing import Any

import yaml
from openapi_spec_validator import validate

from app.contract.build import CONTRACT_PATH, build_openapi, render_yaml
from app.contract.routes import ROUTES

# PRD §21 API groups, mapped to the tag each lives under.
PRD_API_GROUPS = {
    "Authentication": "auth",
    "Profile": "profile",
    "Dashboard": "dashboard",
    "Boards/groups": "groups",
    "Member cards": "members",
    "Status review": "reviews",
    "Invitations": "invitations",
    "Chat": "chat",
    "Notifications": "notifications",
    "Administration": "admin",
}

MONEY_WORDS = re.compile(
    r"amount|currenc|payment|payout|wallet|gift|reward|balance|price|\bfee", re.I
)
# The gifting-board brief re-admits gifts and their amounts: the platform records
# who gave what to whom, but still moves no money (no payments, wallets or balances).
ALLOWED_MONEY_PATHS = re.compile(r"/gifts(/config|/\{gift_id\}/(confirm|dispute|remind|resolve))?$")
ALLOWED_MONEY_FIELDS = {"amount", "entry_amounts", "gift_payment_hours", "advancement_hours"}


def _all_property_names(node: Any) -> list[str]:
    names: list[str] = []
    if isinstance(node, dict):
        for key, value in node.items():  # pyright: ignore[reportUnknownVariableType]
            if key == "properties" and isinstance(value, dict):
                names.extend(str(k) for k in value)  # pyright: ignore[reportUnknownVariableType, reportUnknownArgumentType]
            names.extend(_all_property_names(value))
    elif isinstance(node, list):
        for item in node:  # pyright: ignore[reportUnknownVariableType]
            names.extend(_all_property_names(item))
    return names


def test_contract_is_valid_openapi() -> None:
    validate(build_openapi())  # pyright: ignore[reportArgumentType]


def test_committed_contract_matches_the_code() -> None:
    assert CONTRACT_PATH.read_text(encoding="utf-8") == render_yaml(build_openapi()), (
        "docs/api/openapi.yaml is stale: run `uv run python -m app.contract.build`"
    )


def test_every_prd_api_group_has_routes() -> None:
    tags = {route.tag for route in ROUTES}
    missing = [group for group, tag in PRD_API_GROUPS.items() if tag not in tags]
    assert missing == []


def test_operation_ids_and_paths_are_unique() -> None:
    ids = Counter(route.operation_id for route in ROUTES)
    assert [op for op, n in ids.items() if n > 1] == []
    endpoints = Counter((route.method, route.path) for route in ROUTES)
    assert [e for e, n in endpoints.items() if n > 1] == []


def test_admin_routes_require_staff_access() -> None:
    loose = [r.operation_id for r in ROUTES if r.path.startswith("/admin") and r.access == "public"]
    loose += [
        r.operation_id for r in ROUTES if r.path.startswith("/admin") and r.access == "member"
    ]
    assert loose == []


def test_contract_has_no_money_fields_or_routes() -> None:
    """PRD §3 and acceptance criterion 13: no transfers, payouts or financial returns.

    The gifting-board brief allows the gift ledger itself (gift routes and the
    `amount` field); everything else money-shaped stays out.
    """
    spec = build_openapi()
    offenders = [
        p for p in spec["paths"] if MONEY_WORDS.search(p) and not ALLOWED_MONEY_PATHS.search(p)
    ]
    offenders += [
        n
        for n in _all_property_names(spec["components"])
        if MONEY_WORDS.search(n) and n not in ALLOWED_MONEY_FIELDS
    ]
    assert offenders == []


def test_member_card_contact_fields_are_optional() -> None:
    """Contact details are absent unless the owner shared them (PRD §7.2)."""
    schemas = build_openapi()["components"]["schemas"]
    contact = schemas["MemberContact"]
    assert contact.get("required", []) == []
    assert set(contact["properties"]) == {"phone", "whatsapp_url", "email"}


def test_contract_file_loads_as_yaml() -> None:
    loaded = yaml.safe_load(Path(CONTRACT_PATH).read_text(encoding="utf-8"))
    assert loaded["openapi"].startswith("3.1")
    assert loaded["info"]["title"] == "RISE 20 API"


def test_running_api_matches_the_contract() -> None:
    """Every documented operation exists with the same method and path, and nothing undocumented."""
    from app.main import API_PREFIX, create_app

    served = {
        (method, path.removeprefix(API_PREFIX), op["operationId"])
        for path, item in create_app().openapi()["paths"].items()
        for method, op in item.items()
    }
    documented = {(r.method, r.path, r.operation_id) for r in ROUTES}
    assert sorted(documented - served) == []
    assert sorted(served - documented) == []
