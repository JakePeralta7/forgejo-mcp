"""User and notification tools."""

from __future__ import annotations

from typing import Any

from forgejo_mcp import runtime
from forgejo_mcp.client import Client, request
from forgejo_mcp.helpers._shared import one, paged, success
from forgejo_mcp.results import ListResult, SuccessResult
from forgejo_mcp.schema import Limit, Page, ThreadId, Username


@runtime.forgejo_errors
def do_get_user(client: Client, username: str) -> dict[str, Any]:
    return one(client, "GET", f"/users/{username}")


@runtime.forgejo_errors
def do_get_my_user(client: Client) -> dict[str, Any]:
    return one(client, "GET", "/user")


@runtime.forgejo_errors
def do_search_users(client: Client, q: str, limit: int = 10) -> ListResult:
    return paged(client, "GET", "/users/search", params={"q": q}, limit=limit)


@runtime.forgejo_errors
def do_list_my_repos(client: Client, page: int = 1, limit: int = 50) -> ListResult:
    return paged(client, "GET", "/user/repos", page=page, limit=limit)


@runtime.forgejo_errors
def do_get_notifications(client: Client, page: int = 1, limit: int = 50) -> ListResult:
    return paged(client, "GET", "/notifications", page=page, limit=limit)


@runtime.forgejo_errors
def do_get_notification_thread(client: Client, thread_id: int) -> dict[str, Any]:
    return one(client, "GET", f"/notifications/threads/{thread_id}")


@runtime.forgejo_errors
def do_mark_notifications_read(client: Client) -> dict[str, Any]:
    # Forgejo's PUT /notifications has no per-thread body: `all=true` marks
    # every notification thread read.
    resp = request(client, "PUT", "/notifications", params={"all": "true"})
    try:
        payload = resp.json()
    except ValueError:
        payload = []
    count = len(payload) if isinstance(payload, list) else 0
    return {"marked_read": True, "count": count}


@runtime.forgejo_errors
def do_mark_notification_thread_read(client: Client, thread_id: int) -> SuccessResult:
    return success(client, "PATCH", f"/notifications/threads/{thread_id}")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def get_user(username: Username) -> dict[str, Any]:
    """Get information about a user by username."""
    return do_get_user(runtime.get_client(), username)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def get_my_user() -> dict[str, Any]:
    """Get information about the authenticated user."""
    return do_get_my_user(runtime.get_client())


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def search_users(q: str, limit: Limit = 10) -> ListResult:
    """Search for users matching ``q`` (paginated)."""
    return do_search_users(runtime.get_client(), q, limit)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def list_my_repos(page: Page = 1, limit: Limit = 50) -> ListResult:
    """List repositories owned by the authenticated user (paginated)."""
    return do_list_my_repos(runtime.get_client(), page, limit)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def get_notifications(page: Page = 1, limit: Limit = 50) -> ListResult:
    """List notifications for the authenticated user (paginated)."""
    return do_get_notifications(runtime.get_client(), page, limit)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def get_notification_thread(thread_id: ThreadId) -> dict[str, Any]:
    """Get one notification thread by id."""
    return do_get_notification_thread(runtime.get_client(), thread_id)


def _register_mark_notifications_read() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    def mark_notifications_read() -> dict[str, Any]:
        """Mark every notification thread as read."""
        return do_mark_notifications_read(runtime.get_client())


def _register_mark_notification_thread_read() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    def mark_notification_thread_read(thread_id: ThreadId) -> SuccessResult:
        """Mark one notification thread as read."""
        return do_mark_notification_thread_read(runtime.get_client(), thread_id)


_WRITE_REGISTRARS = (
    _register_mark_notifications_read,
    _register_mark_notification_thread_read,
)


def register_writes() -> None:
    """Register this domain's write tools (idempotency is handled centrally)."""
    for register in _WRITE_REGISTRARS:
        register()


__all__ = [
    "do_get_my_user",
    "do_get_notification_thread",
    "do_get_notifications",
    "do_get_user",
    "do_list_my_repos",
    "do_mark_notification_thread_read",
    "do_mark_notifications_read",
    "do_search_users",
    "get_my_user",
    "get_notification_thread",
    "get_notifications",
    "get_user",
    "list_my_repos",
    "register_writes",
    "search_users",
]
