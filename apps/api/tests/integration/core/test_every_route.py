"""Rules every route must keep, checked against the whole schema so new routes are covered too."""

import re
import uuid
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

# SECURITY.md §1: the only routes that work without a session.
PUBLIC = frozenset(
    {
        "system_health",
        "system_ready",
        "system_config",
        "auth_sign_up",
        "auth_sign_in",
        "auth_sign_out",
        "auth_verify_email",
        "auth_resend_verification",
        "auth_renew_verification",
        "auth_forgot_password",
        "auth_reset_password",
        "auth_confirm_email",
        "auth_google_start",
    }
)


def operations(app: FastAPI) -> list[tuple[str, str, dict[str, Any]]]:
    schema = app.openapi()
    return [
        (method.upper(), path, operation)
        for path, item in schema["paths"].items()
        for method, operation in item.items()
    ]


async def test_every_route_off_the_public_list_needs_a_session(
    client: AsyncClient, running_app: FastAPI
) -> None:
    checked = 0
    for method, path, operation in operations(running_app):
        if operation["operationId"] in PUBLIC:
            continue
        url = re.sub(r"\{[^}]+\}", str(uuid.uuid4()), path)
        response = await client.request(method, url, json={})
        assert (response.status_code, operation["operationId"]) == (
            401,
            operation["operationId"],
        )
        checked += 1
    assert checked > 30


def _resolve(schema: dict[str, Any], node: dict[str, Any]) -> dict[str, Any]:
    while "$ref" in node:
        node = schema["components"]["schemas"][node["$ref"].rsplit("/", 1)[-1]]
    return node


def test_every_json_body_refuses_fields_it_does_not_know(running_app: FastAPI) -> None:
    schema = running_app.openapi()
    bodies = [
        (operation["operationId"], content["application/json"]["schema"])
        for _, _, operation in operations(running_app)
        if "application/json" in (content := operation.get("requestBody", {}).get("content", {}))
    ]
    assert len(bodies) > 15
    for operation_id, body in bodies:
        resolved = _resolve(schema, body)
        assert (operation_id, resolved.get("additionalProperties")) == (operation_id, False)


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
async def test_no_write_is_accepted_from_another_site(client: AsyncClient, method: str) -> None:
    # The middleware runs before routing, so even an unknown path is refused this way.
    response = await client.request(
        method, "/api/v1/transactions", json={}, headers={"Origin": "https://evil.example"}
    )
    assert response.status_code == 403
