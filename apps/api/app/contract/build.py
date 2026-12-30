"""Build the OpenAPI 3.1 document from the route table.

uv run python -m app.contract.build    # writes docs/api/openapi.yaml
"""

import re
from pathlib import Path
from typing import Any, Final

import yaml
from pydantic import BaseModel
from pydantic.json_schema import JsonSchemaMode, JsonSchemaValue, models_json_schema

from app.contract.routes import ROUTES, RouteSpec
from app.schemas.common import ErrorBody

CONTRACT_PATH: Final = Path(__file__).resolve().parents[4] / "docs" / "api" / "openapi.yaml"
API_PREFIX: Final = "/api/v1"
SESSION_COOKIE: Final = "__Host-rise20_session"
REF: Final = "#/components/schemas/{model}"

_ERROR_TEXT: Final = {
    400: "The request could not be applied (for example an expired or used link)",
    401: "Not signed in",
    403: "Signed in, but not allowed to do this",
    404: "Not found, or not visible to you",
    409: "Conflicts with the current state",
    422: "The request body or parameters are invalid",
    429: "Too many attempts; try again later",
}
_ACCESS_TEXT: Final = {
    "public": "Anyone.",
    "member": "Signed-in members.",
    "reviewer": "Members authorised to review this board, moderators and administrators.",
    "moderator": "Moderators and administrators.",
    "admin": "Administrators.",
    "super_admin": "Super administrators only.",
}

type Mode = JsonSchemaMode
type Refs = dict[tuple[Any, JsonSchemaMode], JsonSchemaValue]


def _models() -> list[tuple[type[BaseModel], Mode]]:
    seen: dict[tuple[type[BaseModel], Mode], None] = {(ErrorBody, "serialization"): None}
    for route in ROUTES:
        if route.request is not None:
            seen[(route.request, "validation")] = None
        if route.response is not None:
            seen[(route.response, "serialization")] = None
    return list(seen)


def _path_parameter(name: str) -> dict[str, Any]:
    schema: dict[str, Any] = (
        {"type": "string", "format": "uuid"} if name.endswith("_id") else {"type": "string"}
    )
    return {"name": name, "in": "path", "required": True, "schema": schema}


def _query_parameters(model: type[BaseModel]) -> list[dict[str, Any]]:
    schema = model.model_json_schema(ref_template=REF)
    required = set(schema.get("required", []))
    return [
        {"name": name, "in": "query", "required": name in required, "schema": prop}
        for name, prop in schema["properties"].items()
    ]


def _operation(route: RouteSpec, refs: Refs) -> dict[str, Any]:
    description = f"**Access:** {_ACCESS_TEXT[route.access]}"
    if route.description:
        description = f"{route.description}\n\n{description}"
    op: dict[str, Any] = {
        "operationId": route.operation_id,
        "tags": [route.tag],
        "summary": route.summary,
        "description": description,
        "x-rise20-access": route.access,
    }
    if route.access != "public":
        op["security"] = [{"sessionCookie": []}]

    params = [_path_parameter(n) for n in re.findall(r"{(\w+)}", route.path)]
    if route.query is not None:
        params += _query_parameters(route.query)
    if params:
        op["parameters"] = params

    if route.request is not None:
        op["requestBody"] = {
            "required": True,
            "content": {"application/json": {"schema": refs[(route.request, "validation")]}},
        }

    responses: dict[str, Any] = {}
    if route.media_type == "text/event-stream":
        responses[str(route.status)] = {
            "description": "Event stream",
            "content": {"text/event-stream": {"schema": {"type": "string"}}},
        }
    elif route.media_type.startswith("image/"):
        responses[str(route.status)] = {
            "description": "Profile image",
            "content": {route.media_type: {"schema": {"type": "string", "format": "binary"}}},
        }
    elif route.response is None:
        responses[str(route.status)] = {"description": "Done"}
    else:
        responses[str(route.status)] = {
            "description": "Success",
            "content": {"application/json": {"schema": refs[(route.response, "serialization")]}},
        }
    for code in route.errors:
        responses[str(code)] = {
            "description": _ERROR_TEXT[code],
            "content": {"application/json": {"schema": refs[(ErrorBody, "serialization")]}},
        }
    op["responses"] = responses
    return op


def build_openapi() -> dict[str, Any]:
    refs, definitions = models_json_schema(_models(), ref_template=REF)
    paths: dict[str, dict[str, Any]] = {}
    for route in ROUTES:
        paths.setdefault(f"{API_PREFIX}{route.path}", {})[route.method] = _operation(route, refs)

    tags = sorted({route.tag for route in ROUTES})
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "RISE 20 API",
            "version": "0.1.0",
            "description": (
                "Contract for the RISE 20 web app and any future mobile client.\n\n"
                "- All routes are under `/api/v1` on the same origin as the website.\n"
                f"- Signed-in calls use the HttpOnly `{SESSION_COOKIE}` cookie; "
                "state-changing calls must come from the site's own origin.\n"
                "- Errors use one shape: `{error: {code, message, fields}}`.\n"
                "- Contact details (phone, WhatsApp, email) are returned only where the owner "
                "shared them with the viewer.\n"
                "- No money is handled: there are no payment, transfer or payout operations."
            ),
        },
        "servers": [{"url": "/"}],
        "tags": [{"name": t} for t in tags],
        "paths": paths,
        "components": {
            "schemas": definitions.get("$defs", {}),
            "securitySchemes": {
                "sessionCookie": {"type": "apiKey", "in": "cookie", "name": SESSION_COOKIE}
            },
        },
    }


def render_yaml(spec: dict[str, Any]) -> str:
    return yaml.safe_dump(spec, sort_keys=False, allow_unicode=True, width=100)


def main() -> None:
    CONTRACT_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONTRACT_PATH.write_text(render_yaml(build_openapi()), encoding="utf-8", newline="\n")
    print(f"Wrote {CONTRACT_PATH} ({len(ROUTES)} operations)")


if __name__ == "__main__":
    main()
