"""Forgejo Actions workflow and run tools."""

from __future__ import annotations

from typing import Any

from forgejo_mcp import runtime
from forgejo_mcp.client import Client, request
from forgejo_mcp.helpers._shared import one, paged
from forgejo_mcp.results import DispatchedResult, ListResult
from forgejo_mcp.schema import Branch, Limit, Owner, Page, Repo, RunId, WorkflowId


@runtime.forgejo_errors
def do_list_workflow_runs(
    client: Client,
    owner: str,
    repo: str,
    status: str | None = None,
    event: str | None = None,
    page: int = 1,
    limit: int = 50,
) -> ListResult:
    params: dict[str, Any] = {}
    if status:
        params["status"] = status
    if event:
        params["event"] = event
    return paged(
        client,
        "GET",
        f"/repos/{owner}/{repo}/actions/runs",
        params=params or None,
        page=page,
        limit=limit,
        items_key="workflow_runs",
    )


@runtime.forgejo_errors
def do_get_workflow_run(client: Client, owner: str, repo: str, run_id: int) -> dict[str, Any]:
    return one(client, "GET", f"/repos/{owner}/{repo}/actions/runs/{run_id}")


@runtime.forgejo_errors
def do_list_workflows(
    client: Client, owner: str, repo: str, page: int = 1, limit: int = 50
) -> ListResult:
    return paged(
        client,
        "GET",
        f"/repos/{owner}/{repo}/actions/workflows",
        page=page,
        limit=limit,
        items_key="workflows",
    )


@runtime.forgejo_errors
def do_list_workflow_jobs(
    client: Client,
    owner: str,
    repo: str,
    run_id: int,
    page: int = 1,
    limit: int = 50,
) -> ListResult:
    return paged(
        client,
        "GET",
        f"/repos/{owner}/{repo}/actions/runs/{run_id}/jobs",
        page=page,
        limit=limit,
        items_key="jobs",
    )


@runtime.forgejo_errors
def do_dispatch_workflow(
    client: Client,
    owner: str,
    repo: str,
    workflow_id: str,
    ref: str,
    inputs: dict[str, Any] | None = None,
) -> DispatchedResult:
    payload: dict[str, Any] = {"ref": ref}
    if inputs:
        payload["inputs"] = inputs
    resp = request(
        client,
        "POST",
        f"/repos/{owner}/{repo}/actions/workflows/{workflow_id}/dispatches",
        json=payload,
    )
    return {"dispatched": True, "status": resp.status_code}


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def list_workflow_runs(
    owner: Owner,
    repo: Repo,
    status: str | None = None,
    event: str | None = None,
    page: Page = 1,
    limit: Limit = 50,
) -> ListResult:
    """List Actions workflow runs, optionally filtered by status or event."""
    return do_list_workflow_runs(runtime.get_client(), owner, repo, status, event, page, limit)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def get_workflow_run(owner: Owner, repo: Repo, run_id: RunId) -> dict[str, Any]:
    """Get a single Actions workflow run by id."""
    return do_get_workflow_run(runtime.get_client(), owner, repo, run_id)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def list_workflows(owner: Owner, repo: Repo, page: Page = 1, limit: Limit = 50) -> ListResult:
    """List the workflows defined in a repository (paginated)."""
    return do_list_workflows(runtime.get_client(), owner, repo, page, limit)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def list_workflow_jobs(
    owner: Owner,
    repo: Repo,
    run_id: RunId,
    page: Page = 1,
    limit: Limit = 50,
) -> ListResult:
    """List the jobs of one workflow run (paginated)."""
    return do_list_workflow_jobs(runtime.get_client(), owner, repo, run_id, page, limit)


def _register_dispatch_workflow() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    def dispatch_workflow(
        owner: Owner,
        repo: Repo,
        workflow_id: WorkflowId,
        ref: Branch,
        inputs: dict[str, Any] | None = None,
    ) -> DispatchedResult:
        """Trigger a workflow run via the ``workflow_dispatch`` event."""
        return do_dispatch_workflow(runtime.get_client(), owner, repo, workflow_id, ref, inputs)


_WRITE_REGISTRARS = (_register_dispatch_workflow,)


def register_writes() -> None:
    """Register this domain's write tools (idempotency is handled centrally)."""
    for register in _WRITE_REGISTRARS:
        register()


__all__ = [
    "do_dispatch_workflow",
    "do_get_workflow_run",
    "do_list_workflow_jobs",
    "do_list_workflow_runs",
    "do_list_workflows",
    "get_workflow_run",
    "list_workflow_jobs",
    "list_workflow_runs",
    "list_workflows",
    "register_writes",
]
