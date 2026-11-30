"""Issue and issue-comment tools."""

from __future__ import annotations

from typing import Any

from forgejo_mcp import runtime
from forgejo_mcp.client import Client
from forgejo_mcp.helpers._shared import deleted, one, paged, write, write_labels
from forgejo_mcp.results import DeletedResult, LabelsResult, ListResult
from forgejo_mcp.schema import (
    CommentId,
    Confirm,
    Index,
    IssueType,
    ItemState,
    LabelId,
    LabelIdList,
    LabelIds,
    Labels,
    Limit,
    Owner,
    Page,
    Repo,
    State,
)


def _label_ids(labels: list[int] | list[str] | None) -> list[int] | None:
    if not labels:
        return None
    # Forgejo's CreateIssueOption.labels is []int64, so accept numeric strings.
    return [int(label) for label in labels]


@runtime.forgejo_errors
def do_list_issues(
    client: Client,
    owner: str,
    repo: str,
    state: str | None = None,
    labels: str | None = None,
    type: str | None = None,
    page: int = 1,
    limit: int = 50,
) -> ListResult:
    params: dict[str, Any] = {}
    if state:
        params["state"] = state
    if labels:
        params["labels"] = labels
    if type:
        params["type"] = type
    return paged(
        client,
        "GET",
        f"/repos/{owner}/{repo}/issues",
        params=params or None,
        page=page,
        limit=limit,
    )


@runtime.forgejo_errors
def do_get_issue(client: Client, owner: str, repo: str, index: int) -> dict[str, Any]:
    return one(client, "GET", f"/repos/{owner}/{repo}/issues/{index}")


@runtime.forgejo_errors
def do_create_issue(
    client: Client,
    owner: str,
    repo: str,
    title: str,
    body: str | None = None,
    labels: list[int] | list[str] | None = None,
    assignees: list[str] | None = None,
    milestone: int | None = None,
    due_date: str | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {"title": title}
    if body:
        payload["body"] = body
    ids = _label_ids(labels)
    if ids:
        payload["labels"] = ids
    if assignees:
        payload["assignees"] = assignees
    if milestone is not None:
        payload["milestone"] = milestone
    if due_date:
        payload["due_date"] = due_date
    return write(client, "POST", f"/repos/{owner}/{repo}/issues", json=payload)


@runtime.forgejo_errors
def do_update_issue(
    client: Client,
    owner: str,
    repo: str,
    index: int,
    title: str | None = None,
    body: str | None = None,
    state: str | None = None,
    assignees: list[str] | None = None,
    milestone: int | None = None,
    due_date: str | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    if title is not None:
        payload["title"] = title
    if body is not None:
        payload["body"] = body
    if state is not None:
        payload["state"] = state
    if assignees is not None:
        payload["assignees"] = assignees
    if milestone is not None:
        payload["milestone"] = milestone
    if due_date is not None:
        payload["due_date"] = due_date
    return write(client, "PATCH", f"/repos/{owner}/{repo}/issues/{index}", json=payload)


@runtime.forgejo_errors
def do_list_issue_comments(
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
        f"/repos/{owner}/{repo}/issues/{index}/comments",
        page=page,
        limit=limit,
    )


@runtime.forgejo_errors
def do_create_issue_comment(
    client: Client, owner: str, repo: str, index: int, body: str
) -> dict[str, Any]:
    return write(
        client,
        "POST",
        f"/repos/{owner}/{repo}/issues/{index}/comments",
        json={"body": body},
    )


@runtime.forgejo_errors
def do_edit_issue_comment(
    client: Client,
    owner: str,
    repo: str,
    index: int,
    comment_id: int,
    body: str,
) -> dict[str, Any]:
    return write(
        client,
        "PATCH",
        f"/repos/{owner}/{repo}/issues/comments/{comment_id}",
        json={"body": body},
    )


@runtime.forgejo_errors
def do_delete_issue_comment(
    client: Client, owner: str, repo: str, index: int, comment_id: int
) -> DeletedResult:
    return deleted(client, "DELETE", f"/repos/{owner}/{repo}/issues/comments/{comment_id}")


@runtime.forgejo_errors
def do_add_issue_labels(
    client: Client, owner: str, repo: str, index: int, labels: list[int]
) -> LabelsResult:
    return write_labels(
        client,
        "POST",
        f"/repos/{owner}/{repo}/issues/{index}/labels",
        json={"labels": labels},
    )


@runtime.forgejo_errors
def do_replace_issue_labels(
    client: Client, owner: str, repo: str, index: int, labels: list[int]
) -> LabelsResult:
    return write_labels(
        client,
        "PUT",
        f"/repos/{owner}/{repo}/issues/{index}/labels",
        json={"labels": labels},
    )


@runtime.forgejo_errors
def do_remove_issue_label(
    client: Client, owner: str, repo: str, index: int, label_id: int
) -> DeletedResult:
    return deleted(
        client,
        "DELETE",
        f"/repos/{owner}/{repo}/issues/{index}/labels/{label_id}",
    )


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def list_issues(
    owner: Owner,
    repo: Repo,
    state: State = None,
    labels: Labels = None,
    type: IssueType = None,
    page: Page = 1,
    limit: Limit = 50,
) -> ListResult:
    """List issues. Use ``type='issues'`` to exclude pull requests."""
    return do_list_issues(runtime.get_client(), owner, repo, state, labels, type, page, limit)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def get_issue(owner: Owner, repo: Repo, index: Index) -> dict[str, Any]:
    """Get an issue by its numeric index."""
    return do_get_issue(runtime.get_client(), owner, repo, index)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def list_issue_comments(
    owner: Owner,
    repo: Repo,
    index: Index,
    page: Page = 1,
    limit: Limit = 50,
) -> ListResult:
    """List comments on an issue or pull request (paginated)."""
    return do_list_issue_comments(runtime.get_client(), owner, repo, index, page, limit)


def _register_create_issue() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    def create_issue(
        owner: Owner,
        repo: Repo,
        title: str,
        body: str | None = None,
        labels: LabelIds = None,
        assignees: list[str] | None = None,
        milestone: int | None = None,
        due_date: str | None = None,
    ) -> dict[str, Any]:
        """Create a new issue. ``labels`` is a list of numeric label IDs."""
        return do_create_issue(
            runtime.get_client(),
            owner,
            repo,
            title,
            body,
            labels,
            assignees,
            milestone,
            due_date,
        )


def _register_update_issue() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    def update_issue(
        owner: Owner,
        repo: Repo,
        index: Index,
        title: str | None = None,
        body: str | None = None,
        state: ItemState = None,
        assignees: list[str] | None = None,
        milestone: int | None = None,
        due_date: str | None = None,
    ) -> dict[str, Any]:
        """Update an issue's title, body, state, assignees or milestone."""
        return do_update_issue(
            runtime.get_client(),
            owner,
            repo,
            index,
            title,
            body,
            state,
            assignees,
            milestone,
            due_date,
        )


def _register_create_issue_comment() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    def create_issue_comment(owner: Owner, repo: Repo, index: Index, body: str) -> dict[str, Any]:
        """Add a comment to an issue or pull request."""
        return do_create_issue_comment(runtime.get_client(), owner, repo, index, body)


def _register_edit_issue_comment() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    def edit_issue_comment(
        owner: Owner,
        repo: Repo,
        index: Index,
        comment_id: CommentId,
        body: str,
    ) -> dict[str, Any]:
        """Edit a comment on an issue or pull request."""
        return do_edit_issue_comment(runtime.get_client(), owner, repo, index, comment_id, body)


def _register_delete_issue_comment() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    def delete_issue_comment(
        owner: Owner,
        repo: Repo,
        index: Index,
        comment_id: CommentId,
        confirm: Confirm = False,
    ) -> DeletedResult:
        """Delete a comment (requires confirm=true)."""
        runtime.require_confirm(confirm, "delete_issue_comment")
        return do_delete_issue_comment(runtime.get_client(), owner, repo, index, comment_id)


def _register_add_issue_labels() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    def add_issue_labels(
        owner: Owner, repo: Repo, index: Index, labels: LabelIdList
    ) -> LabelsResult:
        """Add label IDs to an issue without removing existing labels."""
        return do_add_issue_labels(runtime.get_client(), owner, repo, index, labels)


def _register_replace_issue_labels() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    def replace_issue_labels(
        owner: Owner, repo: Repo, index: Index, labels: LabelIdList
    ) -> LabelsResult:
        """Replace all labels on an issue with the supplied label IDs."""
        return do_replace_issue_labels(runtime.get_client(), owner, repo, index, labels)


def _register_remove_issue_label() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    def remove_issue_label(
        owner: Owner, repo: Repo, index: Index, label_id: LabelId
    ) -> DeletedResult:
        """Remove one label from an issue."""
        return do_remove_issue_label(runtime.get_client(), owner, repo, index, label_id)


_WRITE_REGISTRARS = (
    _register_create_issue,
    _register_update_issue,
    _register_create_issue_comment,
    _register_edit_issue_comment,
    _register_delete_issue_comment,
    _register_add_issue_labels,
    _register_replace_issue_labels,
    _register_remove_issue_label,
)


def register_writes() -> None:
    """Register this domain's write tools (idempotency is handled centrally)."""
    for register in _WRITE_REGISTRARS:
        register()


__all__ = [
    "do_add_issue_labels",
    "do_create_issue",
    "do_create_issue_comment",
    "do_delete_issue_comment",
    "do_edit_issue_comment",
    "do_get_issue",
    "do_list_issue_comments",
    "do_list_issues",
    "do_remove_issue_label",
    "do_replace_issue_labels",
    "do_update_issue",
    "get_issue",
    "list_issue_comments",
    "list_issues",
    "register_writes",
]
