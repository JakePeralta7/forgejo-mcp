"""Repository, branch, label, milestone, release, tag and topic tools."""

from __future__ import annotations

from typing import Any

from forgejo_mcp import runtime
from forgejo_mcp.client import Client
from forgejo_mcp.helpers._shared import deleted, one, paged, write
from forgejo_mcp.results import DeletedResult, ListResult
from forgejo_mcp.schema import (
    Branch,
    Confirm,
    Limit,
    Owner,
    Page,
    ReleaseId,
    Repo,
    Sha,
    State,
    TagName,
)


@runtime.forgejo_errors
def do_get_repo(client: Client, owner: str, repo: str) -> dict[str, Any]:
    return one(client, "GET", f"/repos/{owner}/{repo}")


@runtime.forgejo_errors
def do_list_repos(client: Client, owner: str, page: int = 1, limit: int = 50) -> ListResult:
    return paged(client, "GET", f"/users/{owner}/repos", page=page, limit=limit)


@runtime.forgejo_errors
def do_search_repos(client: Client, q: str, page: int = 1, limit: int = 50) -> ListResult:
    return paged(client, "GET", "/repos/search", params={"q": q}, page=page, limit=limit)


@runtime.forgejo_errors
def do_create_repo(
    client: Client,
    name: str,
    private: bool = False,
    description: str | None = None,
    auto_init: bool = False,
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "name": name,
        "private": private,
        "auto_init": auto_init,
    }
    if description:
        body["description"] = description
    return write(client, "POST", "/user/repos", json=body)


@runtime.forgejo_errors
def do_update_repo(
    client: Client,
    owner: str,
    repo: str,
    description: str | None = None,
    private: bool | None = None,
    archived: bool | None = None,
    default_branch: str | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {}
    if description is not None:
        body["description"] = description
    if private is not None:
        body["private"] = private
    if archived is not None:
        body["archived"] = archived
    if default_branch is not None:
        body["default_branch"] = default_branch
    return write(client, "PATCH", f"/repos/{owner}/{repo}", json=body)


@runtime.forgejo_errors
def do_fork_repo(client: Client, owner: str, repo: str) -> dict[str, Any]:
    return write(client, "POST", f"/repos/{owner}/{repo}/forks", json={})


@runtime.forgejo_errors
def do_delete_repo(client: Client, owner: str, repo: str) -> DeletedResult:
    return deleted(client, "DELETE", f"/repos/{owner}/{repo}")


@runtime.forgejo_errors
def do_list_branches(
    client: Client, owner: str, repo: str, page: int = 1, limit: int = 50
) -> ListResult:
    return paged(client, "GET", f"/repos/{owner}/{repo}/branches", page=page, limit=limit)


@runtime.forgejo_errors
def do_get_branch(client: Client, owner: str, repo: str, branch: str) -> dict[str, Any]:
    return one(client, "GET", f"/repos/{owner}/{repo}/branches/{branch}")


@runtime.forgejo_errors
def do_create_branch(
    client: Client, owner: str, repo: str, new_branch: str, old_ref: str
) -> dict[str, Any]:
    return write(
        client,
        "POST",
        f"/repos/{owner}/{repo}/branches",
        json={"new_branch_name": new_branch, "old_ref_name": old_ref},
    )


@runtime.forgejo_errors
def do_delete_branch(client: Client, owner: str, repo: str, branch: str) -> DeletedResult:
    return deleted(client, "DELETE", f"/repos/{owner}/{repo}/branches/{branch}")


@runtime.forgejo_errors
def do_list_labels(
    client: Client, owner: str, repo: str, page: int = 1, limit: int = 50
) -> ListResult:
    return paged(client, "GET", f"/repos/{owner}/{repo}/labels", page=page, limit=limit)


@runtime.forgejo_errors
def do_create_label(client: Client, owner: str, repo: str, name: str, color: str) -> dict[str, Any]:
    return write(
        client,
        "POST",
        f"/repos/{owner}/{repo}/labels",
        json={"name": name, "color": color},
    )


@runtime.forgejo_errors
def do_list_milestones(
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
        f"/repos/{owner}/{repo}/milestones",
        params=params,
        page=page,
        limit=limit,
    )


@runtime.forgejo_errors
def do_create_milestone(
    client: Client,
    owner: str,
    repo: str,
    title: str,
    description: str | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {"title": title}
    if description:
        body["description"] = description
    return write(client, "POST", f"/repos/{owner}/{repo}/milestones", json=body)


@runtime.forgejo_errors
def do_list_repo_topics(client: Client, owner: str, repo: str) -> dict[str, Any]:
    payload = one(client, "GET", f"/repos/{owner}/{repo}/topics")
    return {"topics": payload.get("topics", [])}


@runtime.forgejo_errors
def do_update_repo_topics(
    client: Client, owner: str, repo: str, topics: list[str]
) -> dict[str, Any]:
    result = write(
        client,
        "PUT",
        f"/repos/{owner}/{repo}/topics",
        json={"topics": topics},
    )
    return {"topics": topics, "status": result["status"]}


@runtime.forgejo_errors
def do_list_collaborators(
    client: Client, owner: str, repo: str, page: int = 1, limit: int = 50
) -> ListResult:
    return paged(
        client,
        "GET",
        f"/repos/{owner}/{repo}/collaborators",
        page=page,
        limit=limit,
    )


@runtime.forgejo_errors
def do_list_releases(
    client: Client, owner: str, repo: str, page: int = 1, limit: int = 50
) -> ListResult:
    return paged(client, "GET", f"/repos/{owner}/{repo}/releases", page=page, limit=limit)


@runtime.forgejo_errors
def do_get_release(client: Client, owner: str, repo: str, release_id: int) -> dict[str, Any]:
    return one(client, "GET", f"/repos/{owner}/{repo}/releases/{release_id}")


@runtime.forgejo_errors
def do_create_release(
    client: Client,
    owner: str,
    repo: str,
    tag_name: str,
    name: str | None = None,
    body: str | None = None,
    draft: bool = False,
    prerelease: bool = False,
    target_commitish: str | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "tag_name": tag_name,
        "draft": draft,
        "prerelease": prerelease,
    }
    if name:
        payload["name"] = name
    if body:
        payload["body"] = body
    if target_commitish:
        payload["target_commitish"] = target_commitish
    return write(client, "POST", f"/repos/{owner}/{repo}/releases", json=payload)


@runtime.forgejo_errors
def do_delete_release(client: Client, owner: str, repo: str, release_id: int) -> DeletedResult:
    return deleted(client, "DELETE", f"/repos/{owner}/{repo}/releases/{release_id}")


@runtime.forgejo_errors
def do_list_tags(
    client: Client, owner: str, repo: str, page: int = 1, limit: int = 50
) -> ListResult:
    return paged(client, "GET", f"/repos/{owner}/{repo}/tags", page=page, limit=limit)


@runtime.forgejo_errors
def do_create_tag(
    client: Client,
    owner: str,
    repo: str,
    tag_name: str,
    target: str,
    message: str | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {"tag_name": tag_name, "target": target}
    if message:
        payload["message"] = message
    return write(client, "POST", f"/repos/{owner}/{repo}/tags", json=payload)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def get_repo(owner: Owner, repo: Repo) -> dict[str, Any]:
    """Get a repository by owner and name."""
    return do_get_repo(runtime.get_client(), owner, repo)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def list_repos(owner: Owner, page: Page = 1, limit: Limit = 50) -> ListResult:
    """List repositories owned by ``owner`` (paginated)."""
    return do_list_repos(runtime.get_client(), owner, page, limit)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def search_repos(q: str, page: Page = 1, limit: Limit = 50) -> ListResult:
    """Search for repositories matching ``q`` (paginated)."""
    return do_search_repos(runtime.get_client(), q, page, limit)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def list_branches(owner: Owner, repo: Repo, page: Page = 1, limit: Limit = 50) -> ListResult:
    """List branches in a repository (paginated)."""
    return do_list_branches(runtime.get_client(), owner, repo, page, limit)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def get_branch(owner: Owner, repo: Repo, branch: Branch) -> dict[str, Any]:
    """Get one branch by name."""
    return do_get_branch(runtime.get_client(), owner, repo, branch)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def list_labels(owner: Owner, repo: Repo, page: Page = 1, limit: Limit = 50) -> ListResult:
    """List issue labels in a repository (paginated)."""
    return do_list_labels(runtime.get_client(), owner, repo, page, limit)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def list_milestones(
    owner: Owner,
    repo: Repo,
    state: State = None,
    page: Page = 1,
    limit: Limit = 50,
) -> ListResult:
    """List milestones in a repository (paginated)."""
    return do_list_milestones(runtime.get_client(), owner, repo, state, page, limit)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def list_repo_topics(owner: Owner, repo: Repo) -> dict[str, Any]:
    """List the topics of a repository."""
    return do_list_repo_topics(runtime.get_client(), owner, repo)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def list_collaborators(owner: Owner, repo: Repo, page: Page = 1, limit: Limit = 50) -> ListResult:
    """List a repository's collaborators (paginated)."""
    return do_list_collaborators(runtime.get_client(), owner, repo, page, limit)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def list_releases(owner: Owner, repo: Repo, page: Page = 1, limit: Limit = 50) -> ListResult:
    """List releases in a repository (paginated)."""
    return do_list_releases(runtime.get_client(), owner, repo, page, limit)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def get_release(owner: Owner, repo: Repo, release_id: ReleaseId) -> dict[str, Any]:
    """Get one release by id."""
    return do_get_release(runtime.get_client(), owner, repo, release_id)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def list_tags(owner: Owner, repo: Repo, page: Page = 1, limit: Limit = 50) -> ListResult:
    """List tags in a repository (paginated)."""
    return do_list_tags(runtime.get_client(), owner, repo, page, limit)


def _register_create_repo() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    def create_repo(
        name: str,
        private: bool = False,
        description: str | None = None,
        auto_init: bool = False,
    ) -> dict[str, Any]:
        """Create a repository owned by the authenticated user."""
        return do_create_repo(runtime.get_client(), name, private, description, auto_init)


def _register_update_repo() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    def update_repo(
        owner: Owner,
        repo: Repo,
        description: str | None = None,
        private: bool | None = None,
        archived: bool | None = None,
        default_branch: Branch | None = None,
    ) -> dict[str, Any]:
        """Update repository settings (description, visibility, archive state)."""
        return do_update_repo(
            runtime.get_client(),
            owner,
            repo,
            description,
            private,
            archived,
            default_branch,
        )


def _register_fork_repo() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    def fork_repo(owner: Owner, repo: Repo) -> dict[str, Any]:
        """Fork a repository into the authenticated user's account."""
        return do_fork_repo(runtime.get_client(), owner, repo)


def _register_delete_repo() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    def delete_repo(owner: Owner, repo: Repo, confirm: Confirm = False) -> DeletedResult:
        """Delete a repository (requires confirm=true)."""
        runtime.require_confirm(confirm, "delete_repo")
        return do_delete_repo(runtime.get_client(), owner, repo)


def _register_create_branch() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    def create_branch(
        owner: Owner, repo: Repo, new_branch: Branch, old_ref: Branch
    ) -> dict[str, Any]:
        """Create a branch named ``new_branch`` from ``old_ref``."""
        return do_create_branch(runtime.get_client(), owner, repo, new_branch, old_ref)


def _register_delete_branch() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    def delete_branch(
        owner: Owner, repo: Repo, branch: Branch, confirm: Confirm = False
    ) -> DeletedResult:
        """Delete a branch (requires confirm=true)."""
        runtime.require_confirm(confirm, "delete_branch")
        return do_delete_branch(runtime.get_client(), owner, repo, branch)


def _register_create_label() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    def create_label(owner: Owner, repo: Repo, name: str, color: str) -> dict[str, Any]:
        """Create a label. ``color`` is a hex string like ``#ff0000``."""
        return do_create_label(runtime.get_client(), owner, repo, name, color)


def _register_create_milestone() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    def create_milestone(
        owner: Owner,
        repo: Repo,
        title: str,
        description: str | None = None,
    ) -> dict[str, Any]:
        """Create a milestone."""
        return do_create_milestone(runtime.get_client(), owner, repo, title, description)


def _register_update_repo_topics() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    def update_repo_topics(owner: Owner, repo: Repo, topics: list[str]) -> dict[str, Any]:
        """Replace a repository's topics."""
        return do_update_repo_topics(runtime.get_client(), owner, repo, topics)


def _register_create_release() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    def create_release(
        owner: Owner,
        repo: Repo,
        tag_name: TagName,
        name: str | None = None,
        body: str | None = None,
        draft: bool = False,
        prerelease: bool = False,
        target_commitish: Branch | None = None,
    ) -> dict[str, Any]:
        """Create a release (optionally with a new tag)."""
        return do_create_release(
            runtime.get_client(),
            owner,
            repo,
            tag_name,
            name,
            body,
            draft,
            prerelease,
            target_commitish,
        )


def _register_delete_release() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    def delete_release(
        owner: Owner, repo: Repo, release_id: ReleaseId, confirm: Confirm = False
    ) -> DeletedResult:
        """Delete a release (requires confirm=true)."""
        runtime.require_confirm(confirm, "delete_release")
        return do_delete_release(runtime.get_client(), owner, repo, release_id)


def _register_create_tag() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    def create_tag(
        owner: Owner,
        repo: Repo,
        tag_name: TagName,
        target: Sha,
        message: str | None = None,
    ) -> dict[str, Any]:
        """Create a tag pointing at ``target``."""
        return do_create_tag(runtime.get_client(), owner, repo, tag_name, target, message)


_WRITE_REGISTRARS = (
    _register_create_repo,
    _register_update_repo,
    _register_fork_repo,
    _register_delete_repo,
    _register_create_branch,
    _register_delete_branch,
    _register_create_label,
    _register_create_milestone,
    _register_update_repo_topics,
    _register_create_release,
    _register_delete_release,
    _register_create_tag,
)


def register_writes() -> None:
    """Register this domain's write tools (idempotency is handled centrally)."""
    for register in _WRITE_REGISTRARS:
        register()


__all__ = [
    "do_create_branch",
    "do_create_label",
    "do_create_milestone",
    "do_create_release",
    "do_create_repo",
    "do_create_tag",
    "do_delete_branch",
    "do_delete_release",
    "do_delete_repo",
    "do_fork_repo",
    "do_get_branch",
    "do_get_release",
    "do_get_repo",
    "do_list_branches",
    "do_list_collaborators",
    "do_list_labels",
    "do_list_milestones",
    "do_list_releases",
    "do_list_repo_topics",
    "do_list_repos",
    "do_list_tags",
    "do_search_repos",
    "do_update_repo",
    "do_update_repo_topics",
    "get_branch",
    "get_release",
    "get_repo",
    "list_branches",
    "list_collaborators",
    "list_labels",
    "list_milestones",
    "list_releases",
    "list_repo_topics",
    "list_repos",
    "list_tags",
    "register_writes",
    "search_repos",
]
