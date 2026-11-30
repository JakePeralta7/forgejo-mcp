"""Runtime behaviour: coded errors, redaction, correlation and gates."""

from __future__ import annotations

import logging

import httpx
import pytest
from mcp.server.mcpserver.exceptions import ToolError

from forgejo_mcp import runtime
from forgejo_mcp.runtime import ForgejoMcpError
from tests.fakes import FakeClient, call_tool, make_response


def test_error_carries_code_and_is_a_tool_error() -> None:
    error = ForgejoMcpError("NOT_FOUND", "missing")
    assert isinstance(error, ToolError)
    assert error.code == "NOT_FOUND"
    assert error.message == "missing"
    assert str(error) == "NOT_FOUND: missing"


def test_http_status_maps_to_a_code_and_keeps_the_message() -> None:
    runtime.set_client(FakeClient([make_response({"message": "repo does not exist"}, status=404)]))
    with pytest.raises(ToolError) as caught:
        call_tool("get_repo", {"owner": "alice", "repo": "missing"})
    assert "NOT_FOUND" in str(caught.value)
    assert "repo does not exist" in str(caught.value)


def test_http_auth_failure_maps_to_auth_failed() -> None:
    runtime.set_client(FakeClient([make_response({"message": "bad token"}, status=401)]))
    with pytest.raises(ToolError) as caught:
        call_tool("get_repo", {"owner": "alice", "repo": "r"})
    assert "AUTH_FAILED" in str(caught.value)


def test_value_error_is_wrapped() -> None:
    @runtime.forgejo_errors
    def fails() -> None:
        raise ValueError("bad limit")

    with pytest.raises(ForgejoMcpError) as caught:
        fails()
    assert caught.value.code == "INVALID_INPUT"
    assert "bad limit" in str(caught.value)


def test_transport_error_is_wrapped() -> None:
    @runtime.forgejo_errors
    def fails() -> None:
        raise httpx.ConnectError("connection refused")

    with pytest.raises(ForgejoMcpError) as caught:
        fails()
    assert caught.value.code == "UPSTREAM_ERROR"


def test_anticipated_error_is_preserved() -> None:
    sentinel = runtime.ForgejoMcpError("CONFIRMATION_REQUIRED", "nope")

    @runtime.forgejo_errors
    def fails() -> None:
        raise sentinel

    with pytest.raises(ForgejoMcpError) as caught:
        fails()
    assert caught.value is sentinel


def test_require_confirm() -> None:
    runtime.require_confirm(True, "delete_repo")
    with pytest.raises(ForgejoMcpError) as caught:
        runtime.require_confirm(False, "delete_repo")
    assert caught.value.code == "CONFIRMATION_REQUIRED"
    assert "confirm=true" in str(caught.value)


def test_correlation_id_is_set_during_call_and_reset_after() -> None:
    @runtime.forgejo_errors
    def current() -> str | None:
        return runtime.get_correlation_id()

    cid = current()
    assert cid is not None
    assert len(cid) == 12
    assert runtime.get_correlation_id() is None


def test_sensitive_arguments_are_redacted(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger="forgejo_mcp.runtime")

    @runtime.forgejo_errors
    def tool(username: str, password: str, content: str, body: str) -> str:
        return "ok"

    assert tool("admin", "hunter2", "file contents", "issue body") == "ok"
    safe_args = next(record.safe_args for record in caplog.records if hasattr(record, "safe_args"))
    assert safe_args["username"] == "admin"
    assert safe_args["password"] == "[REDACTED]"
    assert safe_args["content"] == "[REDACTED]"
    assert safe_args["body"] == "[REDACTED]"
    assert "hunter2" not in str(safe_args)


def test_safe_message_redacts_credentials_but_keeps_short_names() -> None:
    text = runtime.safe_message(
        RuntimeError("failed password=hunter2 for 'src/main.py' at https://u:p@host")
    )
    assert "hunter2" not in text
    assert "u:p@" not in text
    assert "'src/main.py'" in text


def test_correlation_filter_fills_missing_field() -> None:
    record = logging.LogRecord("x", logging.INFO, __file__, 1, "msg", (), None)
    assert runtime._CorrelationFilter().filter(record) is True
    assert record.correlation_id == "init"


def test_ensure_writes_allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    runtime.set_read_only(False)
    runtime.ensure_writes_allowed()

    runtime.set_read_only(True)
    with pytest.raises(ForgejoMcpError) as caught:
        runtime.ensure_writes_allowed()
    assert caught.value.code == "READ_ONLY"


def test_get_client_fails_closed() -> None:
    runtime.set_client(None)
    with pytest.raises(ForgejoMcpError) as caught:
        runtime.get_client()
    assert caught.value.code == "CONFIG_ERROR"


def test_schema_validation_is_reported_as_a_tool_error() -> None:
    runtime.set_client(FakeClient())
    with pytest.raises(ToolError) as caught:
        call_tool("get_issue", {"owner": "a", "repo": "b", "index": 0})
    assert "Error executing tool get_issue" in str(caught.value)
