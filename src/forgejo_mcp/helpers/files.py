"""File content, commit and commit-status tools."""

from __future__ import annotations

import base64 as b64
from typing import Any

from forgejo_mcp import runtime
from forgejo_mcp.client import Client, request
from forgejo_mcp.helpers._shared import deleted, one, paged
from forgejo_mcp.results import DeletedResult, FileContentResult, ListResult, list_result
from forgejo_mcp.schema import (
    Base64,
    Branch,
    Confirm,
    Depth,
    FilePath,
    Limit,
    Owner,
    Page,
    Ref,
    Repo,
    RepoPath,
    Sha,
)


@runtime.forgejo_errors
def do_get_file_content(
    client: Client,
    owner: str,
    repo: str,
    filepath: str,
    ref: str | None = None,
) -> FileContentResult:
    content = request(
        client,
        "GET",
        f"/repos/{owner}/{repo}/contents/{filepath}",
        params={"ref": ref} if ref else None,
    ).json()
    if not isinstance(content, dict):
        raise ValueError(f"filepath: {filepath!r} is a directory, not a file")
    encoding = content.get("encoding")
    if encoding == "base64":
        raw = b64.b64decode(content.get("content", "") or "")
    else:
        raw = (content.get("content") or "").encode("utf-8")
    sha: str = content.get("sha") or ""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return {
            "encoding": "base64",
            "size": len(raw),
            "base64": b64.b64encode(raw).decode("ascii"),
            "sha": sha,
        }
    return {"encoding": "utf-8", "size": len(raw), "text": text, "sha": sha}


@runtime.forgejo_errors
def do_list_repo_commits(
    client: Client,
    owner: str,
    repo: str,
    branch: str | None = None,
    page: int = 1,
    limit: int = 50,
) -> ListResult:
    params = {"sha": branch} if branch else None
    return paged(
        client,
        "GET",
        f"/repos/{owner}/{repo}/commits",
        params=params,
        page=page,
        limit=limit,
    )


@runtime.forgejo_errors
def do_get_commit(client: Client, owner: str, repo: str, sha: str) -> dict[str, Any]:
    return one(client, "GET", f"/repos/{owner}/{repo}/git/commits/{sha}")


@runtime.forgejo_errors
def do_get_commit_status(client: Client, owner: str, repo: str, ref: str) -> dict[str, Any]:
    return one(client, "GET", f"/repos/{owner}/{repo}/commits/{ref}/status")


@runtime.forgejo_errors
def do_list_commit_statuses(
    client: Client,
    owner: str,
    repo: str,
    ref: str,
    page: int = 1,
    limit: int = 50,
) -> ListResult:
    return paged(
        client,
        "GET",
        f"/repos/{owner}/{repo}/commits/{ref}/statuses",
        page=page,
        limit=limit,
    )


@runtime.forgejo_errors
def do_list_repo_files(
    client: Client,
    owner: str,
    repo: str,
    path: str = "/",
    depth: int = -1,
    ref: str | None = None,
) -> ListResult:
    """List files in a repository using the Git tree API."""
    if not path.startswith("/"):
        raise ValueError(f"path: must start with '/' (got {path!r})")
    if depth < -1:
        raise ValueError(f"depth: must be >= -1 (got {depth})")

    if ref:
        tree_sha = ref
    else:
        repo_info = one(client, "GET", f"/repos/{owner}/{repo}")
        tree_sha = repo_info.get("default_branch", "main")

    tree_data = one(
        client,
        "GET",
        f"/repos/{owner}/{repo}/git/trees/{tree_sha}",
        params={"recursive": "1", "per_page": 1000},
    )
    entries = tree_data.get("tree", [])
    if not entries:
        return list_result([], page=1, limit=1, total_count=0, query_id=runtime.current_query_id())

    norm_path = path.lstrip("/")
    if norm_path and not norm_path.endswith("/"):
        norm_path += "/"
    base_depth = norm_path.count("/")

    filtered: list[dict[str, Any]] = []
    for entry in entries:
        entry_path = entry.get("path", "")
        if norm_path and not entry_path.startswith(norm_path):
            continue
        if entry_path == norm_path.rstrip("/"):
            continue  # skip the directory itself
        entry_depth = entry_path.count("/") - base_depth
        if depth >= 0 and entry_depth > depth:
            continue
        filtered.append(
            {
                "path": entry_path,
                "type": entry.get("type"),
                "sha": entry.get("sha"),
                "size": entry.get("size"),
                "mode": entry.get("mode"),
            }
        )

    return list_result(
        filtered,
        page=1,
        limit=max(len(filtered), 1),
        total_count=len(filtered),
        query_id=runtime.current_query_id() or runtime.new_correlation_id(),
    )


@runtime.forgejo_errors
def do_create_file(
    client: Client,
    owner: str,
    repo: str,
    filepath: str,
    content: str,
    message: str,
    branch: str | None = None,
    base64: bool = False,
) -> dict[str, Any]:
    data = b64.b64decode(content, validate=True) if base64 else content.encode("utf-8")
    body: dict[str, Any] = {
        "content": b64.b64encode(data).decode("ascii"),
        "message": message,
    }
    if branch:
        body["branch"] = branch
    return request(client, "POST", f"/repos/{owner}/{repo}/contents/{filepath}", json=body).json()


@runtime.forgejo_errors
def do_update_file(
    client: Client,
    owner: str,
    repo: str,
    filepath: str,
    content: str,
    message: str,
    branch: str | None = None,
    sha: str | None = None,
    base64: bool = False,
) -> dict[str, Any]:
    data = b64.b64decode(content, validate=True) if base64 else content.encode("utf-8")
    body: dict[str, Any] = {
        "content": b64.b64encode(data).decode("ascii"),
        "message": message,
    }
    if branch:
        body["branch"] = branch
    if sha:
        body["sha"] = sha
    return request(client, "PUT", f"/repos/{owner}/{repo}/contents/{filepath}", json=body).json()


@runtime.forgejo_errors
def do_delete_file(
    client: Client,
    owner: str,
    repo: str,
    filepath: str,
    message: str,
    branch: str | None = None,
    sha: str | None = None,
) -> DeletedResult:
    if sha is None:
        params = {"ref": branch} if branch else None
        metadata = one(
            client,
            "GET",
            f"/repos/{owner}/{repo}/contents/{filepath}",
            params=params,
        )
        resolved = metadata.get("sha")
        if not isinstance(resolved, str) or not resolved:
            raise runtime.ForgejoMcpError(
                "INVALID_INPUT",
                f"delete_file: could not resolve a blob SHA for {filepath!r}",
            )
        sha = resolved

    body: dict[str, Any] = {"message": message, "sha": sha}
    if branch:
        body["branch"] = branch
    return deleted(
        client,
        "DELETE",
        f"/repos/{owner}/{repo}/contents/{filepath}",
        json=body,
    )


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def get_file_content(
    owner: Owner,
    repo: Repo,
    filepath: FilePath,
    ref: Ref | None = None,
) -> FileContentResult:
    """Read a file. UTF-8 content returns as text; anything else as base64."""
    return do_get_file_content(runtime.get_client(), owner, repo, filepath, ref)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def list_repo_commits(
    owner: Owner,
    repo: Repo,
    branch: Branch | None = None,
    page: Page = 1,
    limit: Limit = 50,
) -> ListResult:
    """List commits in a repository (``branch`` optional, paginated)."""
    return do_list_repo_commits(runtime.get_client(), owner, repo, branch, page, limit)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def get_commit(owner: Owner, repo: Repo, sha: Sha) -> dict[str, Any]:
    """Get a single low-level Git commit by SHA."""
    return do_get_commit(runtime.get_client(), owner, repo, sha)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def get_commit_status(owner: Owner, repo: Repo, ref: Ref) -> dict[str, Any]:
    """Get the combined commit status for a ref."""
    return do_get_commit_status(runtime.get_client(), owner, repo, ref)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def list_commit_statuses(
    owner: Owner,
    repo: Repo,
    ref: Ref,
    page: Page = 1,
    limit: Limit = 50,
) -> ListResult:
    """List individual commit statuses for a ref (paginated)."""
    return do_list_commit_statuses(runtime.get_client(), owner, repo, ref, page, limit)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def list_repo_files(
    owner: Owner,
    repo: Repo,
    path: RepoPath = "/",
    depth: Depth = -1,
    ref: Ref | None = None,
) -> ListResult:
    """List repository files under ``path`` (0-based ``depth``, -1 is unlimited)."""
    return do_list_repo_files(runtime.get_client(), owner, repo, path, depth, ref)


def _register_create_file() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    def create_file(
        owner: Owner,
        repo: Repo,
        filepath: FilePath,
        content: str,
        message: str,
        branch: Branch | None = None,
        base64: Base64 = False,
    ) -> dict[str, Any]:
        """Create a file. Set ``base64=true`` when ``content`` is base64."""
        return do_create_file(
            runtime.get_client(),
            owner,
            repo,
            filepath,
            content,
            message,
            branch,
            base64,
        )


def _register_update_file() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    def update_file(
        owner: Owner,
        repo: Repo,
        filepath: FilePath,
        content: str,
        message: str,
        branch: Branch | None = None,
        sha: Sha | None = None,
        base64: Base64 = False,
    ) -> dict[str, Any]:
        """Update a file. ``sha`` is the current file blob SHA."""
        return do_update_file(
            runtime.get_client(),
            owner,
            repo,
            filepath,
            content,
            message,
            branch,
            sha,
            base64,
        )


def _register_delete_file() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    def delete_file(
        owner: Owner,
        repo: Repo,
        filepath: FilePath,
        message: str,
        branch: Branch | None = None,
        sha: Sha | None = None,
        confirm: Confirm = False,
    ) -> DeletedResult:
        """Delete a file (requires confirm=true); SHA is resolved when omitted."""
        runtime.require_confirm(confirm, "delete_file")
        return do_delete_file(runtime.get_client(), owner, repo, filepath, message, branch, sha)


_WRITE_REGISTRARS = (
    _register_create_file,
    _register_update_file,
    _register_delete_file,
)


def register_writes() -> None:
    """Register this domain's write tools (idempotency is handled centrally)."""
    for register in _WRITE_REGISTRARS:
        register()


__all__ = [
    "do_create_file",
    "do_delete_file",
    "do_get_commit",
    "do_get_commit_status",
    "do_get_file_content",
    "do_list_commit_statuses",
    "do_list_repo_commits",
    "do_list_repo_files",
    "do_update_file",
    "get_commit",
    "get_commit_status",
    "get_file_content",
    "list_commit_statuses",
    "list_repo_commits",
    "list_repo_files",
    "register_writes",
]
