"""Live read-only checks. Skipped unless FORGEJO_INTEGRATION=1.

Start the fixture from ``compose.yaml`` and seed it first::

    docker compose up -d --wait
    docker compose exec -T --user git forgejo forgejo admin user create --admin \
        --username mcp --password mcp-admin-pass --email mcp@example.com \
        --must-change-password=false
    $env:FORGEJO_URL = "http://localhost:3000"
    $env:FORGEJO_ACCESS_TOKEN = "<token>"
    $env:FORGEJO_INTEGRATION = "1"
    uv run pytest -q -m integration

No write tool is exercised here; write checks belong to a dedicated fixture.
"""

from __future__ import annotations

import os

import pytest

from forgejo_mcp import runtime
from forgejo_mcp.helpers import files, issues, pulls, repos
from forgejo_mcp.server import create_client, load_settings

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not os.getenv("FORGEJO_INTEGRATION"),
        reason="set FORGEJO_INTEGRATION=1 and start compose.yaml",
    ),
]

REPO = "mcp-eval"


@pytest.fixture(scope="module")
def client():
    handle = create_client(load_settings())
    runtime.set_client(handle)
    try:
        yield handle
    finally:
        runtime.set_client(None)
        handle.close()


def _owner(client) -> str:
    return client.get("/user").json()["login"]


def _assert_envelope(result: dict) -> None:
    assert isinstance(result["items"], list)
    assert result["returned_count"] == len(result["items"])
    assert isinstance(result["has_more"], bool)
    assert result["query_id"]


def test_current_user(client) -> None:
    assert _owner(client)


def test_list_repositories(client) -> None:
    result = repos.do_list_repos(client, _owner(client), limit=5)
    _assert_envelope(result)
    assert REPO in {item["name"] for item in result["items"]}


def test_list_open_issues(client) -> None:
    result = issues.do_list_issues(client, _owner(client), REPO, state="open", type="issues")
    _assert_envelope(result)
    assert result["total_count"] == 2


def test_get_issue_and_comments(client) -> None:
    issue = issues.do_get_issue(client, _owner(client), REPO, 1)
    assert issue["title"] == "Crash on startup"
    comments = issues.do_list_issue_comments(client, _owner(client), REPO, 1)
    _assert_envelope(comments)
    assert comments["returned_count"] == 1


def test_pull_request_files(client) -> None:
    pull = pulls.do_list_pull_requests(client, _owner(client), REPO)["items"][0]
    changed = pulls.do_list_pull_files(client, _owner(client), REPO, pull["number"])
    _assert_envelope(changed)
    assert {item["filename"] for item in changed["items"]} == {"export.py"}


def test_release_and_tag(client) -> None:
    releases = repos.do_list_releases(client, _owner(client), REPO)
    _assert_envelope(releases)
    assert releases["items"][0]["tag_name"] == "v1.0.0"
    tags = repos.do_list_tags(client, _owner(client), REPO)
    _assert_envelope(tags)
    assert "v1.0.0" in {item["name"] for item in tags["items"]}


def test_readme_content(client) -> None:
    content = files.do_get_file_content(client, _owner(client), REPO, "README.md")
    assert content["encoding"] == "utf-8"
    assert "mcp-eval" in content.get("text", "")
