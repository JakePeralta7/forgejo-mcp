# AGENTS.md

Guidance for AI agents working on the forgejo-mcp codebase.

## Purpose

An MCP server (stdio) for the Forgejo REST API: manage repositories, branches, files, commits, releases, issues, pull requests, Actions workflow runs, organizations, and notifications. Configuration is via environment variables only; see `README.md`.

## Commands and verification tiers

- Install: `uv sync --group dev` (Python >= 3.14; creates `.venv`).
- `check` (edit loop): `uv run ruff check . && uv run ruff format --check . && uv run mypy src`.
- `check:commit`: the above plus `uv run pytest -q`.
- Narrow loop: `uv run pytest tests/test_contracts.py -q` after changing a tool
  signature, env var, or module boundary.
- Run: `uv run python -m forgejo_mcp` with `FORGEJO_URL` and
  `FORGEJO_ACCESS_TOKEN`. Logs go to stderr; stdout is MCP stdio only.
- Build image: `docker build -t forgejo-mcp:dev .`.
- Live read-only checks: start `compose.yaml`, seed it (see `evals/README.md`),
  set `FORGEJO_INTEGRATION=1`, then `uv run pytest -q -m integration`.
- `[tool.mypy]` in `pyproject.toml` targets Python 3.14; install deps
  (`uv sync --group dev`) before trusting editor "import could not be
  resolved" diagnostics.
- The dev shell is Windows PowerShell; prefer temp `.py` files over inline
  `python -c "..."` to avoid quoting problems.

## Layout / architecture

- `src/forgejo_mcp/runtime.py` — the single `MCPServer`, the injected HTTP
  client, the `ContextVar` correlation ID, tool annotations (`READ_ONLY`,
  `WRITE_SAFE`, `WRITE_DESTRUCTIVE`), `ForgejoMcpError`, `require_confirm`,
  `ensure_writes_allowed`, the log-safe argument/error helpers, and the
  `forgejo_errors` decorator. Helpers import this module; it imports no
  helpers, so there is no cycle.
- `src/forgejo_mcp/server.py` — `load_settings(env)` → frozen `Settings` →
  `create_client` → stderr logging → `register_helpers(read_only)` →
  `mcp.run(transport="stdio")`. `access_token` is `field(repr=False)`.
- `src/forgejo_mcp/client.py` — the ONLY module that imports `httpx` (plus
  `runtime` for exception types). It owns the base URL, write gate,
  page/limit validation, envelope unwrapping and the pagination envelope.
- `src/forgejo_mcp/schema.py` — shared `Annotated` argument aliases
  (`Owner`, `Repo`, `Page`, `Limit`, `Index`, `FilePath`, `Confirm`, ...) so
  descriptions and constraints live in one place.
- `src/forgejo_mcp/results.py` — `ListResult`, `DeletedResult`,
  `SuccessResult`, `DispatchedResult`, `FileContentResult` TypedDicts. Returning
  these gives the SDK a real `outputSchema`.
- `src/forgejo_mcp/helpers/` — one module per domain (`user`, `repos`, `files`,
  `issues`, `pulls`, `actions`, `orgs`) plus `_shared.py` (`paged`, `one`,
  `write`, `deleted`, `success`).
- Read tools register when `forgejo_mcp.helpers` is imported. Write tools
  register through `helpers.register_writes()`, called by
  `server.register_helpers` only after settings load and only when
  `FORGEJO_READ_ONLY` is false. **Never** call write registration at module
  import time, and never copy `runtime.READ_ONLY_MODE` into a helper module:
  that is how the old code silently ignored read-only mode.

## Forgejo API conventions

- Base path is `{FORGEJO_URL}/api/v1`; `client.request` joins the path and
  raises on non-2xx.
- Some endpoints return a bare array, some `{"ok": true, "data": [...]}`, and
  Actions returns `{"total_count": n, "workflow_runs": [...]}`. `list_page`
  normalizes all three; pass `items_key` when the key is not `data`,
  `workflow_runs`, `workflows` or `jobs`.
- Paginated list tools request `limit + 1` rows and return
  `items`, `total_count`, `returned_count`, `has_more`, `next_page`,
  `query_id`. `total_count` prefers `x-total-count` and falls back to the
  body's `total_count`, then `null`.
- `labels` on issue creation is `[]int64`; numeric strings are coerced.
- `list_issues(type="issues")` excludes pull requests; without the filter the
  endpoint returns both.
- Branch names are interpolated into the path, so prefer names without `/` in
  fixtures.
- Updates use `PATCH`; file content is base64-encoded by the helper.
- Mutations with no payload still send `json={}`; Forgejo rejects a bodyless
  `POST` with `422: []: Empty Content-Type`.
- Forgejo exposes no Actions "list workflows" endpoint. `list_workflows`
  derives rows from the default-branch Git tree under `.forgejo/workflows/`,
  `.gitea/workflows/` and `.github/workflows/`.
- `delete_file` resolves the current blob SHA when the caller omits `sha`.
  Notification thread reads use `PATCH /notifications/threads/{id}`.

## Tool conventions

- Every tool has annotations: `READ_ONLY` for reads, `WRITE_SAFE` for
  non-destructive writes, `WRITE_DESTRUCTIVE` for deletes and merges.
- Destructive tools (`delete_repo`, `delete_branch`, `delete_file`,
  `delete_release`, `delete_issue_comment`) take `confirm: bool = False` and
  call `runtime.require_confirm(confirm, "<tool>")` before touching the client.
- Free-form update payloads use explicit keyword arguments, not `**kwargs`
  (which the SDK renders as one unusable string parameter).
- Tool docstrings are one line; parameter descriptions come from `schema.py`.
- Never log passwords, access tokens or file contents. `runtime._safe_args`
  redacts by parameter name (`token`, `password`, `content`, `body`, `data`);
  add sensitive names to `runtime._SENSITIVE_KEY` if you introduce one.

## Error handling

- Decorate every `do_*` helper with `@runtime.forgejo_errors` so failures become
  coded `ToolError`s. Confirmation errors raised in a tool wrapper are already
  `ForgejoMcpError` (a `ToolError`), so they pass through unchanged.
- Raise `runtime.ForgejoMcpError(code, message)` for anticipated failures.
  Codes: `INVALID_INPUT`, `AUTH_FAILED`, `FORBIDDEN`, `NOT_FOUND`, `CONFLICT`,
  `RATE_LIMITED`, `UPSTREAM_ERROR`, `HTTP_ERROR`, `READ_ONLY`,
  `CONFIRMATION_REQUIRED`, `CONFIG_ERROR`, `INTERNAL_ERROR`.
- The decorator sets and resets the correlation ID, logs safe arguments, maps
  HTTP status codes, and redacts credentials from messages. A plain
  `RuntimeError` reaches the model as a generic "Error executing tool <name>",
  so never raise one from a helper.

## Config / env conventions

- `.env.example` is the canonical list. `load_settings(env)` accepts a mapping
  so tests do not monkeypatch `os.environ`.
- Required: `FORGEJO_URL` + `FORGEJO_ACCESS_TOKEN`. Optional:
  `FORGEJO_USER_AGENT`, `FORGEJO_TIMEOUT`, `FORGEJO_TLS_INSECURE`,
  `FORGEJO_READ_ONLY`, `FORGEJO_MAX_ROWS`.
- `FORGEJO_TLS_INSECURE` must be applied to the transport itself: httpx ignores
  `Client(verify=...)` when a custom transport is supplied.
- Booleans accept `true/false/1/0/yes/no/on/off` (case-insensitive); invalid
  values abort startup. `tests/test_contracts.py` fails on an env var missing
  from `.env.example`.

## Testing rules

- No network calls in unit tests. `tests/fakes.py` provides `FakeClient`,
  `make_response`, `make_settings` and `call_tool`; `tests/conftest.py` clears
  the injected client and resets runtime flags after every test.
- Domain tests call `do_*` helpers directly with a recording client and assert
  request path/params plus result shaping.
- `tests/test_contracts.py` introspects `runtime.mcp.list_tools()` and asserts
  the registry matches `EXPECTED_TOOLS` and the README table, every tool has
  annotations and a one-line description, no tool exposes `kwargs`, list output
  schemas are the envelope, write tools are not registered at import,
  read-only mode skips write registration, only `client.py`/`runtime.py` import
  httpx, and helpers do not read the environment.
- `tests/test_runtime.py` covers error codes, redaction, correlation IDs and
  the write gate.
- Live checks live in `tests/test_integration.py` and are skipped unless
  `FORGEJO_INTEGRATION=1`. They are read-only by design.
- The evaluation set is `evals/forgejo.xml`; its answers assume the seeded
  fixture described in `evals/README.md`.

## Add a new tool (recipe)

1. Add a `do_<tool>(client: Client, ...)` helper in the right domain module; for
   lists use `_shared.paged`, for one object `_shared.one`, for mutations
   `_shared.write`/`deleted`.
2. Validate identifiers through the `schema.py` aliases and page bounds through
   `paged`/`validate_page`.
3. Add a thin synchronous `@runtime.mcp.tool(annotations=...)` wrapper with a
   one-line docstring. Reads are module-level; writes go inside the module's
   `_register_*` function and its `_WRITE_REGISTRARS` tuple.
4. Destructive tools take `confirm: Confirm = False` and call
   `runtime.require_confirm`.
5. Add a helper test and update `tests/test_contracts.py`'s `EXPECTED_TOOLS`,
   `DESTRUCTIVE`, `CONFIRM_TOOLS`, and the README tool table.
6. Run `uv run pytest tests/test_contracts.py -q`, then `check:commit`.

## Docs index

| Doc | Trust | Consult when |
| --- | --- | --- |
| `README.md` | Live | Configuring the server, tool list, result envelopes |
| `.env.example` | Live | Adding or renaming an environment variable |
| `pyproject.toml` | Live | Dependencies, scripts, Python version |
| `compose.yaml` | Live | Running the seeded Forgejo for integration/evals |
| `evals/forgejo.xml` | Live | Evaluation questions and stable answers |
| `AGENTS.md` | Live | Commands, layout, conventions, verification tiers |

Code and this instruction file win over Live docs; Live docs win over
`README.md` prose where they disagree. If you change a convention, change this
file in the same commit.

## Releasing

Every push to `main` runs lint, typecheck, tests, docker build and integration
(`ci.yml`); the release workflow (`release.yml`) then runs mypy + tests and
publishes `ghcr.io/<owner>/<repo>:<version>` and `:latest` (SBOM + provenance
attestations), where `version` is read from `pyproject.toml`. Before
publishing, the release workflow fails closed if the `ghcr.io` `<version>`
tag already exists — version tags are immutable, so a push that does not bump
`version` fails the release at that gate. Releasing = bump `version` in
`pyproject.toml` and push to main. Git tags are not used for releases.
