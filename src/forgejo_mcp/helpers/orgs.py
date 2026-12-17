"""Organization and team tools."""

from __future__ import annotations

from typing import Any

from forgejo_mcp import runtime
from forgejo_mcp.client import Client
from forgejo_mcp.helpers._shared import paged, write
from forgejo_mcp.results import ListResult
from forgejo_mcp.schema import Limit, Org, Page, Query, Username


@runtime.forgejo_errors
def do_list_user_orgs(client: Client, username: str, page: int = 1, limit: int = 50) -> ListResult:
    return paged(client, "GET", f"/users/{username}/orgs", page=page, limit=limit)


@runtime.forgejo_errors
def do_list_org_repos(client: Client, org: str, page: int = 1, limit: int = 50) -> ListResult:
    return paged(client, "GET", f"/orgs/{org}/repos", page=page, limit=limit)


@runtime.forgejo_errors
def do_list_org_members(client: Client, org: str, page: int = 1, limit: int = 50) -> ListResult:
    return paged(client, "GET", f"/orgs/{org}/members", page=page, limit=limit)


@runtime.forgejo_errors
def do_search_org_teams(
    client: Client,
    org: str,
    q: str | None = None,
    page: int = 1,
    limit: int = 50,
) -> ListResult:
    params = {"q": q} if q else None
    return paged(
        client,
        "GET",
        f"/orgs/{org}/teams/search",
        params=params,
        page=page,
        limit=limit,
    )


@runtime.forgejo_errors
def do_create_org_repo(
    client: Client,
    org: str,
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
    return write(client, "POST", f"/orgs/{org}/repos", json=body)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def list_user_orgs(username: Username, page: Page = 1, limit: Limit = 50) -> ListResult:
    """List a user's organizations (paginated)."""
    return do_list_user_orgs(runtime.get_client(), username, page, limit)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def list_org_repos(org: Org, page: Page = 1, limit: Limit = 50) -> ListResult:
    """List an organization's repositories (paginated)."""
    return do_list_org_repos(runtime.get_client(), org, page, limit)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def list_org_members(org: Org, page: Page = 1, limit: Limit = 50) -> ListResult:
    """List an organization's members (paginated)."""
    return do_list_org_members(runtime.get_client(), org, page, limit)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
def search_org_teams(
    org: Org,
    q: Query | None = None,
    page: Page = 1,
    limit: Limit = 50,
) -> ListResult:
    """Search teams in an organization by name (``q`` optional)."""
    return do_search_org_teams(runtime.get_client(), org, q, page, limit)


def _register_create_org_repo() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    def create_org_repo(
        org: Org,
        name: str,
        private: bool = False,
        description: str | None = None,
        auto_init: bool = False,
    ) -> dict[str, Any]:
        """Create a repository owned by an organization."""
        return do_create_org_repo(runtime.get_client(), org, name, private, description, auto_init)


def register_writes() -> None:
    """Register this domain's write tools."""
    _register_create_org_repo()


__all__ = [
    "do_create_org_repo",
    "do_list_org_members",
    "do_list_org_repos",
    "do_list_user_orgs",
    "do_search_org_teams",
    "list_org_members",
    "list_org_repos",
    "list_user_orgs",
    "register_writes",
    "search_org_teams",
]
