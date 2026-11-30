"""Pull request, review and diff tools."""

from __future__ import annotations

from typing import Any

from forgejo_mcp import runtime
from forgejo_mcp.client import Client, request
from forgejo_mcp.helpers._shared import one, paged, write
from forgejo_mcp.results import ListResult
from forgejo_mcp.schema import (
    Branch,
    Index,
    ItemState,
    Limit,
    Owner,
    Page,
    Repo,
    ReviewId,
    State,
)


@runtime.forgejo_errors
def do_list_pull_requests(
    client: Client,
    owner: str,
    repo: str,
    state: str | None = None,
    page: int = 1,
    limit: int = 50,
) -> ListResult:
    params = {"state": state} if state else None
    return paged(
        client,
        "GET",
        f"/repos/{owner}/{repo}/pulls",
        params=params,
        page=page,
        limit=limit,
    )


@runtime.forgejo_errors
def do_get_pull_request(client: Client, owner: str, repo: str, index: int) -> dict[str, Any]:
    return one(client, "GET", f"/repos/{owner}/{repo}/pulls/{index}")


@runtime.forgejo_errors
def do_create_pull_request(
    client: Client,
    owner: str,
    repo: str,
    title: str,
    head: str,
    base: str,
    body: str | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {"title": title, "head": head, "base": base}
    if body:
        payload["body"] = body
    return write(client, "POST", f"/repos/{owner}/{repo}/pulls", json=payload)


@runtime.forgejo_errors
def do_update_pull_request(
    client: Client,
    owner: str,
    repo: str,
    index: int,
    title: str | None = None,
    body: str | None = None,
    state: str | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    if title is not None:
        payload["title"] = title
    if body is not None:
        payload["body"] = body
    if state is not None:
        payload["state"] = state
    return write(client, "PATCH", f"/repos/{owner}/{repo}/pulls/{index}", json=payload)


@runtime.forgejo_errors
def do_merge_pull_request(
    client: Client, owner: str, repo: str, index: int, method: str = "merge"
) -> dict[str, Any]:
    resp = request(
        client,
        "POST",
        f"/repos/{owner}/{repo}/pulls/{index}/merge",
        json={"Do": method},
    )
    # Forgejo answers a successful merge with 200 and an empty body.
    return {"merged": True, "status": resp.status_code}


@runtime.forgejo_errors
def do_list_pull_reviews(
    client: Client,
    owner: str,
    repo: str,
    index: int,
    page: int = 1,
    limit: int = 50,
) -> ListResult:
    return paged(
        client,
        "GET",
        f"/repos/{owner}/{repo}/pulls/{index}/reviews",
        page=page,
        limit=limit,
    )


@runtime.forgejo_errors
def do_get_pull_review(
    client: Client, owner: str, repo: str, index: int, review_id: int
) -> dict[str, Any]:
    return one(client, "GET", f"/repos/{owner}/{repo}/pulls/{index}/reviews/{review_id}")


@runtime.forgejo_errors
def do_list_pull_review_comments(
    client: Client,
    owner: str,
    repo: str,
    index: int,
    review_id: int,
    page: int = 1,
    limit: int = 50,
) -> ListResult:
    return paged(
        client,
        "GET",
        f"/repos/{owner}/{repo}/pulls/{index}/reviews/{review_id}/comments",
        page=page,
        limit=limit,
    )


@runtime.forgejo_errors
def do_list_pull_files(
    client: Client,
    owner: str,
    repo: str,
    index: int,
    page: int = 1,
    limit: int = 50,
) -> ListResult:
    return paged(
        client,
        "GET",
        f"/repos/{owner}/{repo}/pulls/{index}/files",
        page=page,
        limit=limit,
    )


@runtime.forgejo_errors
def do_list_pull_commits(
    client: Client,
    owner: str,
    repo: str,
    index: int,
    page: int = 1,
    limit: int = 50,
) -> ListResult:
    return paged(
        client,
        "GET",
        f"/repos/{owner}/{repo}/pulls/{index}/commits",
        page=page,
        limit=limit,
    )


@runtime.forgejo_errors
def do_create_pull_review(
    client: Client,
    owner: str,
    repo: str,
    index: int,
    event: str,
    body: str | None = None,
    comments: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {"event": event}
    if body:
        payload["body"] = body
    if comments:
        payload["comments"] = comments
    return write(
        client,
        "POST",
        f"/repos/{owner}/{repo}/pulls/{index}/reviews",
        json=payload,
    )


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def list_pull_requests(
    owner: Owner,
    repo: Repo,
    state: State = None,
    page: Page = 1,
    limit: Limit = 50,
) -> ListResult:
    """List pull requests, optionally filtered by state (paginated)."""
    return do_list_pull_requests(runtime.get_client(), owner, repo, state, page, limit)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def get_pull_request(owner: Owner, repo: Repo, index: Index) -> dict[str, Any]:
    """Get a pull request by its numeric index."""
    return do_get_pull_request(runtime.get_client(), owner, repo, index)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def list_pull_reviews(
    owner: Owner,
    repo: Repo,
    index: Index,
    page: Page = 1,
    limit: Limit = 50,
) -> ListResult:
    """List reviews on a pull request (paginated)."""
    return do_list_pull_reviews(runtime.get_client(), owner, repo, index, page, limit)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def get_pull_review(owner: Owner, repo: Repo, index: Index, review_id: ReviewId) -> dict[str, Any]:
    """Get a specific review on a pull request."""
    return do_get_pull_review(runtime.get_client(), owner, repo, index, review_id)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def list_pull_review_comments(
    owner: Owner,
    repo: Repo,
    index: Index,
    review_id: ReviewId,
    page: Page = 1,
    limit: Limit = 50,
) -> ListResult:
    """List comments on a specific pull request review (paginated)."""
    return do_list_pull_review_comments(
        runtime.get_client(), owner, repo, index, review_id, page, limit
    )


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def list_pull_files(
    owner: Owner,
    repo: Repo,
    index: Index,
    page: Page = 1,
    limit: Limit = 50,
) -> ListResult:
    """List the files changed by a pull request (paginated)."""
    return do_list_pull_files(runtime.get_client(), owner, repo, index, page, limit)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def list_pull_commits(
    owner: Owner,
    repo: Repo,
    index: Index,
    page: Page = 1,
    limit: Limit = 50,
) -> ListResult:
    """List the commits in a pull request (paginated)."""
    return do_list_pull_commits(runtime.get_client(), owner, repo, index, page, limit)


def _register_create_pull_request() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    def create_pull_request(
        owner: Owner,
        repo: Repo,
        title: str,
        head: Branch,
        base: Branch,
        body: str | None = None,
    ) -> dict[str, Any]:
        """Create a pull request. ``head`` is the source, ``base`` the target."""
        return do_create_pull_request(runtime.get_client(), owner, repo, title, head, base, body)


def _register_update_pull_request() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    def update_pull_request(
        owner: Owner,
        repo: Repo,
        index: Index,
        title: str | None = None,
        body: str | None = None,
        state: ItemState = None,
    ) -> dict[str, Any]:
        """Update a pull request's title, body, and/or state."""
        return do_update_pull_request(runtime.get_client(), owner, repo, index, title, body, state)


def _register_merge_pull_request() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    def merge_pull_request(
        owner: Owner, repo: Repo, index: Index, method: str = "merge"
    ) -> dict[str, Any]:
        """Merge a pull request (merge, rebase, rebase-merge, squash, ...)."""
        return do_merge_pull_request(runtime.get_client(), owner, repo, index, method)


def _register_create_pull_review() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    def create_pull_review(
        owner: Owner,
        repo: Repo,
        index: Index,
        event: str,
        body: str | None = None,
        comments: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Submit a review. ``event`` in APPROVED/REQUEST_CHANGES/COMMENT."""
        return do_create_pull_review(
            runtime.get_client(), owner, repo, index, event, body, comments
        )


_WRITE_REGISTRARS = (
    _register_create_pull_request,
    _register_update_pull_request,
    _register_merge_pull_request,
    _register_create_pull_review,
)


def register_writes() -> None:
    """Register this domain's write tools (idempotency is handled centrally)."""
    for register in _WRITE_REGISTRARS:
        register()


__all__ = [
    "do_create_pull_request",
    "do_create_pull_review",
    "do_get_pull_request",
    "do_get_pull_review",
    "do_list_pull_commits",
    "do_list_pull_files",
    "do_list_pull_review_comments",
    "do_list_pull_reviews",
    "do_list_pull_requests",
    "do_merge_pull_request",
    "do_update_pull_request",
    "get_pull_request",
    "get_pull_review",
    "list_pull_commits",
    "list_pull_files",
    "list_pull_requests",
    "list_pull_review_comments",
    "list_pull_reviews",
    "register_writes",
]
