"""Structural contracts: registry, docs, annotations, env and boundaries."""

from __future__ import annotations

import asyncio
import re
import subprocess
import sys
from pathlib import Path

import pytest

from forgejo_mcp import helpers, runtime, server

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "forgejo_mcp"
README = (ROOT / "README.md").read_text(encoding="utf-8", errors="replace")
ENV_EXAMPLE = (ROOT / ".env.example").read_text(encoding="utf-8")

EXPECTED_TOOLS = set(
    """
    add_issue_labels
    create_branch
    create_file
    create_issue
    create_issue_comment
    create_label
    create_milestone
    create_org_repo
    create_pull_request
    create_pull_review
    create_release
    create_repo
    create_tag
    delete_branch
    delete_file
    delete_issue_comment
    delete_release
    delete_repo
    dispatch_workflow
    edit_issue_comment
    fork_repo
    get_branch
    get_commit
    get_commit_status
    get_file_content
    get_issue
    get_my_user
    get_notification_thread
    get_notifications
    get_pull_request
    get_pull_review
    get_release
    get_repo
    get_user
    get_workflow_run
    list_branches
    list_collaborators
    list_commit_statuses
    list_issue_comments
    list_issues
    list_labels
    list_milestones
    list_my_repos
    list_org_members
    list_org_repos
    list_pull_commits
    list_pull_files
    list_pull_requests
    list_pull_review_comments
    list_pull_reviews
    list_releases
    list_repo_commits
    list_repo_files
    list_repo_topics
    list_repos
    list_tags
    list_user_orgs
    list_workflow_jobs
    list_workflow_runs
    list_workflows
    mark_notification_thread_read
    mark_notifications_read
    merge_pull_request
    remove_issue_label
    replace_issue_labels
    search_org_teams
    search_repos
    search_users
    update_file
    update_issue
    update_pull_request
    update_repo
    update_repo_topics
    """.split()
)

READ_PREFIXES = ("get_", "list_", "search_")
READ_TOOLS = {name for name in EXPECTED_TOOLS if name.startswith(READ_PREFIXES)}
WRITE_TOOLS = EXPECTED_TOOLS - READ_TOOLS
DESTRUCTIVE = {
    "delete_branch",
    "delete_file",
    "delete_issue_comment",
    "delete_release",
    "delete_repo",
    "merge_pull_request",
}
CONFIRM_TOOLS = {
    "delete_branch",
    "delete_file",
    "delete_issue_comment",
    "delete_release",
    "delete_repo",
}
ENVELOPE = {"items", "total_count", "returned_count", "has_more", "next_page", "query_id"}
_ENV_LITERAL = re.compile(r"FORGEJO_[A-Z0-9_]+")
_ENV_READ = re.compile(
    r"""(?:os\.environ|env)(?:\[\s*["']([A-Za-z_][A-Za-z0-9_]*)["']|\.get\(\s*["']([A-Za-z_][A-Za-z0-9_]*)["'])"""
)


def _tools() -> list[object]:
    helpers.register_writes()
    return asyncio.run(runtime.mcp.list_tools())


def _has_description(schema: dict) -> bool:
    if schema.get("description"):
        return True
    return any(branch.get("description") for branch in schema.get("anyOf", []))


def test_registered_tool_names_match_the_plan() -> None:
    names = {tool.name for tool in _tools()}
    assert names == EXPECTED_TOOLS


def test_write_registration_is_idempotent() -> None:
    before = len(_tools())
    helpers.register_writes()
    assert len(_tools()) == before


def test_read_only_import_registers_only_read_tools() -> None:
    code = (
        "import asyncio\n"
        "from forgejo_mcp import runtime\n"
        "print(len(asyncio.run(runtime.mcp.list_tools())))\n"
    )
    result = subprocess.run(
        [sys.executable, "-B", "-c", code],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    assert int(result.stdout.strip()) == len(READ_TOOLS)


def test_fresh_import_defaults_to_read_only_and_blocks_writes() -> None:
    code = (
        "from forgejo_mcp import runtime\n"
        "print(runtime.READ_ONLY_MODE)\n"
        "try:\n"
        "    runtime.ensure_writes_allowed()\n"
        "except Exception as exc:\n"
        "    print(getattr(exc, 'code', type(exc).__name__))\n"
        "else:\n"
        "    print('ALLOWED')\n"
    )
    result = subprocess.run(
        [sys.executable, "-B", "-c", code],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip().splitlines() == ["True", "READ_ONLY"]


def test_readme_documents_every_tool() -> None:
    documented = set(re.findall(r"^\|\s+`([a-z0-9_]+)\(", README, re.MULTILINE))
    assert documented == EXPECTED_TOOLS


def test_read_only_mode_skips_write_registration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    called: list[bool] = []
    monkeypatch.setattr(helpers, "register_writes", lambda: called.append(True))

    server.register_helpers(read_only=True)
    assert called == []

    server.register_helpers(read_only=False)
    assert called == [True]


def test_main_wires_read_only_and_runs_stdio(monkeypatch: pytest.MonkeyPatch) -> None:
    from tests.fakes import make_settings

    calls: dict[str, object] = {}
    settings = make_settings(read_only=True, max_rows=25)
    monkeypatch.setattr(server, "load_settings", lambda: settings)
    monkeypatch.setattr(server, "create_client", lambda _: object())
    monkeypatch.setattr(helpers, "register_writes", lambda: calls.setdefault("writes", True))
    monkeypatch.setattr(runtime.mcp, "run", lambda **kwargs: calls.setdefault("run", kwargs))

    server.main()

    assert "writes" not in calls
    assert calls["run"] == {"transport": "stdio"}
    assert runtime.get_max_rows() == 25
    assert runtime.READ_ONLY_MODE is True


def test_tool_annotations_match_their_category() -> None:
    for tool in _tools():
        annotations = tool.annotations
        assert annotations is not None, tool.name
        assert annotations.open_world_hint is True, tool.name
        if tool.name in READ_TOOLS:
            assert annotations.read_only_hint is True, tool.name
            assert annotations.destructive_hint is False, tool.name
            assert annotations.idempotent_hint is True, tool.name
        else:
            assert annotations.read_only_hint is False, tool.name
            assert annotations.idempotent_hint is False, tool.name


def test_destructive_tools_are_marked_destructive() -> None:
    for tool in _tools():
        assert tool.annotations is not None, tool.name
        assert bool(tool.annotations.destructive_hint) == (tool.name in DESTRUCTIVE), tool.name


def test_destructive_tools_require_confirm() -> None:
    for tool in _tools():
        properties = (tool.input_schema or {}).get("properties", {})
        if tool.name in CONFIRM_TOOLS:
            assert "confirm" in properties, tool.name
        else:
            assert "confirm" not in properties, tool.name


def test_tool_descriptions_are_one_line() -> None:
    for tool in _tools():
        assert tool.description, tool.name
        assert "\n" not in tool.description, tool.name


def test_no_tool_exposes_a_kwargs_string() -> None:
    for tool in _tools():
        properties = (tool.input_schema or {}).get("properties", {})
        assert "kwargs" not in properties, tool.name


def test_key_parameters_have_descriptions() -> None:
    described = {
        "owner",
        "repo",
        "page",
        "limit",
        "index",
        "filepath",
        "confirm",
        "state",
        "labels",
        "type",
        "ref",
        "path",
        "depth",
    }
    for tool in _tools():
        for name, schema in (tool.input_schema or {}).get("properties", {}).items():
            if name in described:
                assert _has_description(schema), f"{tool.name}.{name}"


def test_list_output_schemas_are_the_envelope() -> None:
    for tool in _tools():
        paginated = tool.name.startswith(("list_", "search_"))
        if tool.name == "list_repo_topics":
            paginated = False
        if paginated:
            assert tool.output_schema is not None, tool.name
            assert set(tool.output_schema["properties"]) == ENVELOPE, tool.name


def test_typed_output_schemas_for_deletes_and_files() -> None:
    tools = {tool.name: tool for tool in _tools()}
    assert set(tools["delete_repo"].output_schema["properties"]) == {
        "deleted",
        "status",
    }
    assert set(tools["get_file_content"].output_schema["properties"]) == {
        "encoding",
        "size",
        "sha",
        "text",
        "base64",
    }


def test_server_metadata_is_exposed() -> None:
    assert runtime.mcp.name == "forgejo-mcp"
    assert runtime.mcp.title == "Forgejo"
    assert runtime.mcp.description
    assert runtime.mcp.instructions
    assert runtime.mcp.version


def test_only_client_and_runtime_import_httpx() -> None:
    importers = {
        path.name for path in SRC.rglob("*.py") if "httpx" in path.read_text(encoding="utf-8")
    }
    assert importers == {"client.py", "runtime.py"}, importers


def test_helpers_do_not_read_the_environment() -> None:
    for path in (SRC / "helpers").glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "os.environ" not in text, path.name
        assert "FORGEJO_" not in text, path.name


def test_env_contract() -> None:
    documented = set(re.findall(r"^([A-Z][A-Z0-9_]*)=", ENV_EXAMPLE, re.MULTILINE))
    used: set[str] = set()
    for path in SRC.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        used.update(_ENV_LITERAL.findall(text))
        for match in _ENV_READ.finditer(text):
            key = match.group(1) or match.group(2)
            if key and key.startswith("FORGEJO_"):
                used.add(key)
    assert used <= documented, f"undocumented env vars: {sorted(used - documented)}"


def test_boot_check_with_env_example() -> None:
    env = dict(re.findall(r"^([A-Z][A-Z0-9_]*)=(.*)$", ENV_EXAMPLE, re.MULTILINE))
    settings = server.load_settings(env)
    assert settings.url == "https://codeberg.org"
    assert settings.read_only is True
    assert settings.max_rows == 100
    assert settings.user_agent.startswith("forgejo-mcp/")
