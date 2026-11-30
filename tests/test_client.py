"""HTTP seam: client construction, request routing and pagination envelopes."""

from __future__ import annotations

import httpx
import pytest
import respx

import forgejo_mcp.server as server
from forgejo_mcp import runtime
from forgejo_mcp.client import (
    json_body,
    list_page,
    pagination_params,
    request,
    validate_page,
)
from forgejo_mcp.runtime import ForgejoMcpError
from tests.fakes import make_settings


class TestCreateClient:
    def test_tls_insecure_is_forwarded_to_the_transport(self, monkeypatch):
        transport_calls: dict[str, object] = {}
        client_calls: dict[str, object] = {}

        def fake_transport(*, verify=True, limits=None):
            transport_calls["verify"] = verify
            return object()

        class FakeClient:
            def __init__(self, **kwargs):
                client_calls.update(kwargs)

        monkeypatch.setattr(server, "create_transport", fake_transport)
        monkeypatch.setattr(server, "Client", FakeClient)

        server.create_client(make_settings(tls_insecure=True))

        assert transport_calls["verify"] is False
        assert client_calls["verify"] is False
        assert client_calls["base_url"] == "https://forgejo.invalid/api/v1"
        headers = client_calls["headers"]
        assert headers["Authorization"] == "token secret-token"

    def test_secure_default(self, monkeypatch):
        transport_calls: dict[str, object] = {}

        def fake_transport(*, verify=True, limits=None):
            transport_calls["verify"] = verify
            return object()

        monkeypatch.setattr(server, "create_transport", fake_transport)
        monkeypatch.setattr(server, "Client", lambda **kwargs: object())

        server.create_client(make_settings())

        assert transport_calls["verify"] is True


class TestRequest:
    @respx.mock
    def test_request_joins_api_v1_path(self):
        route = respx.get("https://forgejo.invalid/api/v1/repos/a/b").respond(json={})
        client = httpx.Client(base_url="https://forgejo.invalid/api/v1")
        request(client, "GET", "repos/a/b")
        assert route.called
        assert route.calls[0].request.url.path == "/api/v1/repos/a/b"

    @respx.mock
    def test_request_forwards_params_and_json(self):
        route = respx.post("https://forgejo.invalid/api/v1/repos/a/b/issues").respond(json={})
        client = httpx.Client(base_url="https://forgejo.invalid/api/v1")
        request(
            client,
            "POST",
            "/repos/a/b/issues",
            params={"state": "open"},
            json={"title": "x"},
        )
        assert route.called
        assert dict(route.calls[0].request.url.params) == {"state": "open"}
        assert route.calls[0].request.content == b'{"title":"x"}'

    @respx.mock
    def test_request_raises_on_non_2xx(self):
        respx.get("https://forgejo.invalid/api/v1/repos/a/b").respond(
            status_code=404, text="Not Found"
        )
        client = httpx.Client(base_url="https://forgejo.invalid/api/v1")
        with pytest.raises(httpx.HTTPStatusError):
            request(client, "GET", "/repos/a/b")

    @respx.mock
    def test_write_is_blocked_in_read_only_mode(self):
        client = httpx.Client(base_url="https://forgejo.invalid/api/v1")
        runtime.set_read_only(True)
        with pytest.raises(ForgejoMcpError) as caught:
            request(client, "POST", "/repos/a/b/issues", json={"title": "x"})
        assert caught.value.code == "READ_ONLY"


class TestListPage:
    @respx.mock
    def test_probe_row_sets_has_more_and_next_page(self):
        route = respx.get("https://forgejo.invalid/api/v1/user/repos").respond(
            json=[{"id": 1}, {"id": 2}, {"id": 3}],
            headers={"x-total-count": "7"},
        )
        client = httpx.Client(base_url="https://forgejo.invalid/api/v1")
        result = list_page(client, "GET", "/user/repos", page=1, limit=2)

        assert route.calls[0].request.url.params["limit"] == "3"
        assert result["items"] == [{"id": 1}, {"id": 2}]
        assert result["returned_count"] == 2
        assert result["has_more"] is True
        assert result["next_page"] == 2
        assert result["total_count"] == 7
        assert result["query_id"]

    @respx.mock
    def test_total_count_is_none_without_header_or_body(self):
        respx.get("https://forgejo.invalid/api/v1/user/repos").respond(json=[])
        client = httpx.Client(base_url="https://forgejo.invalid/api/v1")
        result = list_page(client, "GET", "/user/repos")

        assert result["total_count"] is None
        assert result["has_more"] is False
        assert result["next_page"] is None

    @respx.mock
    def test_search_envelope_is_unwrapped(self):
        respx.get("https://forgejo.invalid/api/v1/repos/search").respond(
            json={"ok": True, "data": [{"name": "r"}]}
        )
        client = httpx.Client(base_url="https://forgejo.invalid/api/v1")
        result = list_page(client, "GET", "/repos/search", params={"q": "r"})

        assert result["items"] == [{"name": "r"}]
        assert result["total_count"] is None

    @respx.mock
    def test_actions_body_total_count_is_used(self):
        respx.get("https://forgejo.invalid/api/v1/x/actions/runs").respond(
            json={"total_count": 9, "workflow_runs": [{"id": 1}]}
        )
        client = httpx.Client(base_url="https://forgejo.invalid/api/v1")
        result = list_page(client, "GET", "/x/actions/runs", items_key="workflow_runs")

        assert result["items"] == [{"id": 1}]
        assert result["total_count"] == 9

    def test_limit_is_clamped_to_max_rows(self):
        runtime.set_max_rows(2)
        page, limit = validate_page(1, 50)
        assert (page, limit) == (1, 2)


class TestJsonBody:
    def test_empty_body_becomes_success(self):
        assert json_body(
            httpx.Response(204, content=b"", request=httpx.Request("GET", "https://x"))
        ) == {"success": True, "status": 204}

    def test_object_body_passes_through(self):
        response = httpx.Response(200, json={"id": 1}, request=httpx.Request("GET", "https://x"))
        assert json_body(response) == {"id": 1}


class TestPaginationParams:
    def test_empty(self):
        assert pagination_params() == {}

    def test_page(self):
        assert pagination_params(page=2) == {"page": 2}

    def test_limit_clamped(self):
        runtime.set_max_rows(100)
        assert pagination_params(limit=500)["limit"] == 100

    def test_page_below_one_raises(self):
        with pytest.raises(ValueError, match=r"page: must be >= 1 \(got 0\)"):
            pagination_params(page=0)

    def test_limit_below_one_raises(self):
        with pytest.raises(ValueError, match=r"limit: must be >= 1 \(got 0\)"):
            pagination_params(limit=0)
