"""The only place forgejo-mcp talks HTTP.

Provides a small, pagination-aware wrapper around an ``httpx.Client`` so domain
helpers never touch httpx directly. All paths are joined onto
``{FORGEJO_URL}/api/v1``.
"""

from __future__ import annotations

from typing import Any

import httpx

from forgejo_mcp import runtime
from forgejo_mcp.results import ListResult, list_result

MAX_PAGE_LIMIT = runtime.DEFAULT_MAX_ROWS

_DEFAULT_LIMITS = httpx.Limits(
    max_connections=20,
    max_keepalive_connections=5,
    keepalive_expiry=30.0,
)

_WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

# Public alias so helpers never import httpx directly (contract-enforced).
Client = httpx.Client


def create_transport(
    *, verify: bool = True, limits: httpx.Limits | None = None
) -> httpx.BaseTransport:
    """Create an HTTP transport with pooling and the requested TLS policy.

    The transport must carry ``verify`` itself: ``httpx.Client`` ignores its own
    ``verify`` argument whenever a custom transport is supplied.
    """
    return httpx.HTTPTransport(verify=verify, limits=limits or _DEFAULT_LIMITS)


def request(
    client: httpx.Client,
    method: str,
    path: str,
    *,
    params: dict[str, Any] | None = None,
    json: dict[str, Any] | None = None,
) -> httpx.Response:
    """Send a request against the Forgejo REST API and raise on non-2xx.

    ``path`` is relative to ``/api/v1`` (leading slash optional). Non-2xx
    responses raise :class:`httpx.HTTPStatusError`, which the
    ``@runtime.forgejo_errors`` decorator converts into a coded ToolError.
    """
    if method.upper() in _WRITE_METHODS:
        runtime.ensure_writes_allowed()
    url = path if path.startswith("/") else f"/{path}"
    resp = client.request(method, url, params=params, json=json)
    resp.raise_for_status()
    return resp


def json_body(resp: httpx.Response) -> dict[str, Any]:
    """Return a JSON object, or a small success envelope for empty bodies."""
    if resp.status_code == 204 or not resp.content:
        return {"success": True, "status": resp.status_code}
    try:
        payload = resp.json()
    except ValueError:
        return {"success": True, "status": resp.status_code}
    if isinstance(payload, dict):
        return payload
    return {"items": payload, "status": resp.status_code}


def validate_page(page: int, limit: int, max_rows: int | None = None) -> tuple[int, int]:
    """Validate and clamp the page/limit pair used by paginated list tools."""
    if not isinstance(page, int) or isinstance(page, bool) or page < 1:
        raise ValueError(f"page: must be >= 1 (got {page!r})")
    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
        raise ValueError(f"limit: must be >= 1 (got {limit!r})")
    cap = runtime.get_max_rows() if max_rows is None else max_rows
    return page, min(limit, cap)


def pagination_params(page: int | None = None, limit: int | None = None) -> dict[str, Any]:
    """Build ``page``/``limit`` query params, clamping ``limit`` to the cap."""
    params: dict[str, Any] = {}
    if page is not None:
        if page < 1:
            raise ValueError(f"page: must be >= 1 (got {page})")
        params["page"] = page
    if limit is not None:
        if limit < 1:
            raise ValueError(f"limit: must be >= 1 (got {limit})")
        params["limit"] = min(limit, runtime.get_max_rows())
    return params


def _header_total(resp: httpx.Response) -> int | None:
    raw = resp.headers.get("x-total-count")
    if raw is None or raw == "":
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def _body_total(body: Any) -> int | None:
    if not isinstance(body, dict):
        return None
    value = body.get("total_count")
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return None


def _extract_rows(
    body: Any, items_key: str | None = None
) -> tuple[list[dict[str, Any]], int | None]:
    """Normalize the array, ``{ok, data}``, and Actions list envelopes."""
    if isinstance(body, list):
        return body, None
    if not isinstance(body, dict):
        return [], None

    keys: list[str] = []
    if items_key:
        keys.append(items_key)
    keys.extend(("data", "workflow_runs", "workflows", "jobs"))
    for key in keys:
        value = body.get(key)
        if isinstance(value, list):
            return value, _body_total(body)
    return [], _body_total(body)


def list_page(
    client: httpx.Client,
    method: str,
    path: str,
    *,
    params: dict[str, Any] | None = None,
    page: int = 1,
    limit: int = 50,
    items_key: str | None = None,
) -> ListResult:
    """Fetch one page plus a probe row and return the standard envelope.

    Requesting ``limit + 1`` rows makes ``has_more`` reliable even when the
    server omits ``x-total-count``. ``total_count`` prefers the header and falls
    back to the body's ``total_count`` (Actions endpoints) or ``None``.
    """
    page, limit = validate_page(page, limit)
    query = dict(params or {})
    query["page"] = page
    query["limit"] = limit + 1
    resp = request(client, method, path, params=query)
    rows, body_total = _extract_rows(resp.json(), items_key)
    total = _header_total(resp)
    if total is None:
        total = body_total
    return list_result(
        rows,
        page=page,
        limit=limit,
        total_count=total,
        query_id=runtime.current_query_id() or runtime.new_correlation_id(),
    )


__all__ = [
    "Client",
    "MAX_PAGE_LIMIT",
    "create_transport",
    "json_body",
    "list_page",
    "pagination_params",
    "request",
    "validate_page",
]
