# forgejo-mcp

An MCP server (stdio) for the [Forgejo](https://forgejo.org) REST API. Connect
your AI assistant to any Forgejo or Gitea instance (e.g. Codeberg) to manage
repositories, branches, files, commits, releases, issues, pull requests,
Actions workflow runs, organizations, and notifications through natural
language.

Single Python package, one HTTP client created at startup, configuration via
environment variables only. Built on the official
[`mcp`](https://pypi.org/project/mcp/) SDK (high-level server API) and `httpx`.

> **Safety model:** reads are always available. Write tools are only
> registered when `FORGEJO_READ_ONLY=false`. Destructive tools additionally
> require `confirm=true`, and every tool carries MCP annotations so clients can
> warn before mutating anything. These are defense-in-depth measures, not a
> substitute for access control in Forgejo: use a dedicated, least-privilege
> access token.

## Configuration

| Variable                  | Required | Default                 | Description                                                        |
| ------------------------- | -------- | ----------------------- | ------------------------------------------------------------------ |
| `FORGEJO_URL`             | yes      | —                       | Forgejo instance base URL, e.g. `https://codeberg.org`             |
| `FORGEJO_ACCESS_TOKEN`    | yes      | —                       | Personal access token                                              |
| `FORGEJO_USER_AGENT`      | no       | `forgejo-mcp/<version>` | HTTP `User-Agent` header                                           |
| `FORGEJO_TIMEOUT`         | no       | `30`                    | HTTP request timeout, seconds                                      |
| `FORGEJO_TLS_INSECURE`    | no       | `false`                 | `true` disables TLS certificate verification (self-signed)         |
| `FORGEJO_READ_ONLY`       | no       | `true`                  | `true` does not register any write tool (default); set `false` to enable writes |
| `FORGEJO_MAX_ROWS`        | no       | `100`                   | Hard cap on rows returned by a paginated list tool                 |

Missing `FORGEJO_URL`/`FORGEJO_ACCESS_TOKEN` or an invalid value aborts startup
with a clear error. Booleans accept `true/false/1/0/yes/no/on/off`
(case-insensitive). `.env.example` is the canonical list.

Create a token at *Settings → Applications → Access Tokens* with the scopes
your operations need (e.g. `read:repository`, `write:issue`,
`write:repository`).

## Result shapes

All requests are scoped to `{FORGEJO_URL}/api/v1`. Paginated list tools accept
`page`/`limit` and return a uniform envelope:

```json
{
  "items": [{"number": 1, "title": "Bug"}],
  "total_count": 42,
  "returned_count": 1,
  "has_more": true,
  "next_page": 2,
  "query_id": "abc123def456"
}
```

`limit` defaults to 50 and is clamped to `FORGEJO_MAX_ROWS`. The helper fetches
one extra probe row, so `has_more` and `next_page` are reliable even when the
server omits `x-total-count`; `total_count` is `null` in that case. `query_id`
is the same correlation ID written to stderr, so a tool call can be lined up
with server logs.

`get_*` tools return the Forgejo object directly. Writes return the created or
updated object, `{"deleted": true, "status": 204}` for deletes, and
`{"success": true, "status": 204}` when the API returns no body.

Failures are MCP tool errors with a code prefix: `INVALID_INPUT`, `NOT_FOUND`,
`AUTH_FAILED`, `FORBIDDEN`, `CONFLICT`, `RATE_LIMITED`, `UPSTREAM_ERROR`,
`READ_ONLY`, `CONFIRMATION_REQUIRED`, `CONFIG_ERROR`, `HTTP_ERROR` or
`INTERNAL_ERROR`. Driver messages are redacted before they reach the model;
tokens, passwords and file contents are never logged.

## Tools

### User & notifications
| Tool | Description |
| --- | --- |
| `get_user(username)` | Get info about a user |
| `get_my_user()` | Get the authenticated user |
| `search_users(q, limit=10)` | Search for users |
| `list_my_repos(page, limit)` | List repositories owned by the authenticated user |
| `get_notifications(page, limit)` | List user notifications |
| `get_notification_thread(thread_id)` | Get one notification thread |
| `mark_notifications_read()` | Mark all notifications read |
| `mark_notification_thread_read(thread_id)` | Mark one notification thread read |

### Repositories
| Tool | Description |
| --- | --- |
| `get_repo(owner, repo)` | Get a repository |
| `list_repos(owner, page, limit)` | List an owner's repositories |
| `search_repos(q, page, limit)` | Search repositories |
| `create_repo(name, private, description, auto_init)` | Create a repository |
| `update_repo(owner, repo, description, private, archived, default_branch)` | Update repository settings |
| `fork_repo(owner, repo)` | Fork a repository |
| `delete_repo(owner, repo, confirm)` | Delete a repository |
| `list_branches(owner, repo, page, limit)` | List branches |
| `get_branch(owner, repo, branch)` | Get one branch |
| `create_branch(owner, repo, new_branch, old_ref)` | Create a branch |
| `delete_branch(owner, repo, branch, confirm)` | Delete a branch |
| `list_labels(owner, repo, page, limit)` | List issue labels |
| `create_label(owner, repo, name, color)` | Create a label |
| `list_milestones(owner, repo, state, page, limit)` | List milestones |
| `create_milestone(owner, repo, title, description)` | Create a milestone |
| `list_repo_topics(owner, repo)` | List a repo's topics |
| `update_repo_topics(owner, repo, topics)` | Replace a repo's topics |
| `list_collaborators(owner, repo, page, limit)` | List collaborators |
| `list_releases(owner, repo, page, limit)` | List releases |
| `get_release(owner, repo, release_id)` | Get one release |
| `create_release(owner, repo, tag_name, name, body, draft, prerelease, target_commitish)` | Create a release |
| `delete_release(owner, repo, release_id, confirm)` | Delete a release |
| `list_tags(owner, repo, page, limit)` | List tags |
| `create_tag(owner, repo, tag_name, target, message)` | Create a tag |

### Files & commits
| Tool | Description |
| --- | --- |
| `get_file_content(owner, repo, filepath, ref)` | Read a file (UTF-8 text or `{encoding:base64,...}`) |
| `list_repo_commits(owner, repo, branch, page, limit)` | List commits |
| `get_commit(owner, repo, sha)` | Get a single Git commit |
| `get_commit_status(owner, repo, ref)` | Get the combined commit status |
| `list_commit_statuses(owner, repo, ref, page, limit)` | List individual commit statuses |
| `list_repo_files(owner, repo, path, depth, ref)` | List repository files |
| `create_file(owner, repo, filepath, content, message, branch, base64)` | Create a file |
| `update_file(owner, repo, filepath, content, message, branch, sha, base64)` | Update a file |
| `delete_file(owner, repo, filepath, message, branch, sha, confirm)` | Delete a file (resolves the blob SHA when `sha` is omitted) |

### Issues
| Tool | Description |
| --- | --- |
| `list_issues(owner, repo, state, labels, type, page, limit)` | List issues (`type='issues'` excludes PRs) |
| `get_issue(owner, repo, index)` | Get an issue |
| `create_issue(owner, repo, title, body, labels, assignees, milestone, due_date)` | Create an issue (`labels` = numeric IDs) |
| `update_issue(owner, repo, index, title, body, state, assignees, milestone, due_date)` | Update an issue |
| `list_issue_comments(owner, repo, index, page, limit)` | List issue/PR comments |
| `create_issue_comment(owner, repo, index, body)` | Add a comment |
| `edit_issue_comment(owner, repo, index, comment_id, body)` | Edit a comment |
| `delete_issue_comment(owner, repo, index, comment_id, confirm)` | Delete a comment |
| `add_issue_labels(owner, repo, index, labels)` | Add labels to an issue |
| `replace_issue_labels(owner, repo, index, labels)` | Replace all labels on an issue |
| `remove_issue_label(owner, repo, index, label_id)` | Remove one label from an issue |

### Pull requests & reviews
| Tool | Description |
| --- | --- |
| `list_pull_requests(owner, repo, state, page, limit)` | List pull requests |
| `get_pull_request(owner, repo, index)` | Get a pull request |
| `create_pull_request(owner, repo, title, head, base, body)` | Create a pull request |
| `update_pull_request(owner, repo, index, title, body, state)` | Update a pull request |
| `merge_pull_request(owner, repo, index, method)` | Merge a pull request |
| `list_pull_reviews(owner, repo, index, page, limit)` | List PR reviews |
| `get_pull_review(owner, repo, index, review_id)` | Get a PR review |
| `list_pull_review_comments(owner, repo, index, review_id, page, limit)` | List comments on a PR review |
| `list_pull_files(owner, repo, index, page, limit)` | List files changed by a PR |
| `list_pull_commits(owner, repo, index, page, limit)` | List commits in a PR |
| `create_pull_review(owner, repo, index, event, body)` | Submit a PR review |

### CI/CD Actions
| Tool | Description |
| --- | --- |
| `list_workflow_runs(owner, repo, status, event, page, limit)` | List workflow runs |
| `get_workflow_run(owner, repo, run_id)` | Get a workflow run |
| `list_workflows(owner, repo, page, limit)` | List workflow files under `.forgejo/`, `.gitea/` or `.github/workflows` (tree-derived) |
| `list_workflow_jobs(owner, repo, run_id, page, limit)` | List jobs of a workflow run |
| `dispatch_workflow(owner, repo, workflow_id, ref, inputs)` | Trigger `workflow_dispatch` |

### Organizations
| Tool | Description |
| --- | --- |
| `list_user_orgs(username, page, limit)` | List a user's organizations |
| `list_org_repos(org, page, limit)` | List an org's repositories |
| `create_org_repo(org, name, private, description, auto_init)` | Create a repository owned by an organization |
| `list_org_members(org, page, limit)` | List an org's members |
| `search_org_teams(org, q, page, limit)` | Search teams in an org |

## Example configuration

```json
{
  "mcpServers": {
    "forgejo": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/YOURNAME/forgejo-mcp", "forgejo-mcp"],
      "env": {
        "FORGEJO_URL": "https://codeberg.org",
        "FORGEJO_ACCESS_TOKEN": "<your personal access token>"
      }
    }
  }
}
```

With Docker, pass secrets through from your environment so they never appear
in the config file:

```json
{
  "mcpServers": {
    "forgejo": {
      "command": "docker",
      "args": ["run", "-i", "--rm",
        "-e", "FORGEJO_URL",
        "-e", "FORGEJO_ACCESS_TOKEN",
        "ghcr.io/YOURNAME/forgejo-mcp:latest"]
    }
  }
}
```

`-e VAR` without a value passes the variable through from your shell.

### Self-signed certificates

Set `FORGEJO_TLS_INSECURE=true` only for a trusted instance with a self-signed
certificate. The flag is applied to the HTTP transport itself, which is what
httpx actually consults when a custom transport is supplied.

## Development

```bash
uv sync --group dev   # install deps into .venv
uv run ruff check .
uv run ruff format --check .
uv run mypy src
uv run pytest -q      # unit tests (httpx mocked, no network)
docker build -t forgejo-mcp:dev .
```

Entrypoint: `python -m forgejo_mcp` (stdio transport only). Logs go to stderr;
stdout is MCP stdio only.

Live read-only checks are opt-in:

```powershell
$env:FORGEJO_URL = "https://codeberg.org"
$env:FORGEJO_ACCESS_TOKEN = "..."
$env:FORGEJO_INTEGRATION = "1"
uv run pytest -q -m integration
```

## Evaluations

`evals/forgejo.xml` contains ten read-only questions over the seeded fixture
described in `evals/README.md`.

## Releasing

Every push to `main` runs mypy + tests, then publishes
`ghcr.io/<owner>/<repo>:<version>` + `:latest` (with SBOM and provenance
attestations), where `<version>` is read from `version` in `pyproject.toml`.
Version tags are immutable: the release workflow refuses to overwrite an
existing `<version>` tag (fail-closed), so to release, bump the version and
merge to main — a push without a bump fails the release. Git tags are not used.

## License

[MIT](LICENSE)
