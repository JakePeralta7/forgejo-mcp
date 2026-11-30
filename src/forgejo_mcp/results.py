"""Typed result envelopes returned by the tool helpers.

Returning TypedDicts instead of ``dict[str, Any]`` lets the MCP SDK publish a
real ``outputSchema`` and validate ``structuredContent``.
"""

from __future__ import annotations

from typing import Any, Literal, TypedDict


class ListResult(TypedDict):
    """Uniform envelope for paginated list tools."""

    items: list[dict[str, Any]]
    total_count: int | None
    returned_count: int
    has_more: bool
    next_page: int | None
    query_id: str


class DeletedResult(TypedDict):
    """Envelope for delete operations."""

    deleted: bool
    status: int


class SuccessResult(TypedDict):
    """Envelope for writes that return no JSON body."""

    success: bool
    status: int


class DispatchedResult(TypedDict):
    """Envelope for workflow dispatch calls."""

    dispatched: bool
    status: int


class FileContentResult(TypedDict, total=False):
    """A text file, or a base64 envelope for binary content."""

    encoding: Literal["utf-8", "base64"]
    size: int
    sha: str
    text: str
    base64: str


class LabelsResult(TypedDict):
    """Envelope for label mutation calls that return the affected labels."""

    labels: list[dict[str, Any]]
    status: int


def list_result(
    rows: list[dict[str, Any]],
    *,
    page: int,
    limit: int,
    total_count: int | None,
    query_id: str,
) -> ListResult:
    """Trim the probe row and build the standard pagination envelope."""
    has_more = len(rows) > limit
    items = rows[:limit]
    return {
        "items": items,
        "total_count": total_count,
        "returned_count": len(items),
        "has_more": has_more,
        "next_page": page + 1 if has_more else None,
        "query_id": query_id,
    }


__all__ = [
    "DeletedResult",
    "DispatchedResult",
    "FileContentResult",
    "LabelsResult",
    "ListResult",
    "SuccessResult",
    "list_result",
]
