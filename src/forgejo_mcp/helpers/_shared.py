"""Small helpers shared by the domain modules."""

from __future__ import annotations

from typing import Any

from forgejo_mcp.client import Client, json_body, list_page, request
from forgejo_mcp.results import DeletedResult, LabelsResult, ListResult, SuccessResult


def paged(
    client: Client,
    method: str,
    path: str,
    *,
    params: dict[str, Any] | None = None,
    page: int = 1,
    limit: int = 50,
    items_key: str | None = None,
) -> ListResult:
    """Fetch one page and return the standard pagination envelope."""
    return list_page(
        client,
        method,
        path,
        params=params,
        page=page,
        limit=limit,
        items_key=items_key,
    )


def one(
    client: Client,
    method: str,
    path: str,
    *,
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Fetch a single JSON object."""
    payload = request(client, method, path, params=params).json()
    if not isinstance(payload, dict):
        raise ValueError("expected a JSON object from the Forgejo API")
    return payload


def write(
    client: Client,
    method: str,
    path: str,
    *,
    json: dict[str, Any] | None = None,
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Perform a mutation and normalize an empty body into a success envelope."""
    return json_body(request(client, method, path, params=params, json=json))


def deleted(
    client: Client,
    method: str,
    path: str,
    *,
    json: dict[str, Any] | None = None,
    params: dict[str, Any] | None = None,
) -> DeletedResult:
    """Perform a delete and return the standard deletion envelope."""
    resp = request(client, method, path, params=params, json=json)
    return {"deleted": True, "status": resp.status_code}


def success(
    client: Client,
    method: str,
    path: str,
    *,
    json: dict[str, Any] | None = None,
    params: dict[str, Any] | None = None,
) -> SuccessResult:
    """Perform a write whose response body is not needed."""
    resp = request(client, method, path, params=params, json=json)
    return {"success": True, "status": resp.status_code}


def write_labels(
    client: Client,
    method: str,
    path: str,
    *,
    json: dict[str, Any] | None = None,
) -> LabelsResult:
    """Perform a label mutation and normalize its array body into an envelope."""
    resp = request(client, method, path, json=json)
    payload: Any = resp.json() if resp.content else []
    if isinstance(payload, list):
        labels = payload
    elif isinstance(payload, dict):
        labels = payload.get("labels") or payload.get("items") or []
    else:
        labels = []
    return {"labels": labels, "status": resp.status_code}


__all__ = ["deleted", "one", "paged", "success", "write", "write_labels"]
