# Evaluations

`forgejo.xml` contains ten read-only questions over the `mcp-eval` fixture that
`seed.py` creates on a local Forgejo instance.

## Start the fixture

```powershell
docker compose up -d --wait
docker compose exec -T --user git forgejo forgejo admin user create `
  --admin --username mcp --password mcp-admin-pass `
  --email mcp@example.com --must-change-password=false
$env:FORGEJO_URL = "http://localhost:3000"
$env:FORGEJO_ADMIN_USER = "mcp"
$env:FORGEJO_ADMIN_PASSWORD = "mcp-admin-pass"
uv run python evals/seed.py
```

The script is idempotent: it deletes and recreates `mcp-eval`, then adds two
issues, a comment, a label, a milestone, a branch, a pull request and a
release. Pass `--print-token` to print a freshly created access token on the
last stdout line.

## Run the server against it

```powershell
$env:FORGEJO_URL = "http://localhost:3000"
$env:FORGEJO_ACCESS_TOKEN = "<token from seed.py --print-token>"
$env:FORGEJO_READ_ONLY = "true"
uv run python -m forgejo_mcp
```

Use the evaluation runner from the MCP builder skill, or answer the questions
manually with `list_issues`, `get_issue`, `list_issue_comments`,
`list_pull_requests`, `list_pull_files`, `list_releases` and `list_branches`.
Every answer is stable for the seeded fixture.

## Live read-only checks

The same fixture backs the opt-in integration suite:

```powershell
$env:FORGEJO_INTEGRATION = "1"
uv run pytest -q -m integration
```
