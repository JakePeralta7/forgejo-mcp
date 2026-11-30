"""Seed the local Forgejo fixture used by ``evals/forgejo.xml``.

The compose file starts a fresh Forgejo with an install lock. Create an admin
first (CI does this through the container CLI), then run::

    $env:FORGEJO_URL = "http://localhost:3000"
    $env:FORGEJO_ADMIN_USER = "mcp"
    $env:FORGEJO_ADMIN_PASSWORD = "mcp-admin-pass"
    uv run python evals/seed.py

With ``--print-token`` the last stdout line is the access token, so CI can pipe
it into ``FORGEJO_ACCESS_TOKEN``. The script is idempotent: it deletes and
recreates the ``mcp-eval`` repository.
"""

from __future__ import annotations

import argparse
import base64
import os
import sys
import uuid

import httpx

REPO = "mcp-eval"
DESCRIPTION = "Read-only evaluation fixture for forgejo-mcp"


def _client(base_url: str, **kwargs) -> httpx.Client:
    return httpx.Client(base_url=f"{base_url.rstrip('/')}/api/v1", timeout=20, **kwargs)


def create_token(base_url: str, user: str, password: str) -> str:
    """Create an admin API token with basic auth and return it."""
    with _client(base_url, auth=(user, password)) as client:
        response = client.post(
            f"/users/{user}/tokens",
            json={"name": f"mcp-eval-{uuid.uuid4().hex[:8]}", "scopes": ["all"]},
        )
        response.raise_for_status()
        return response.json()["sha1"]


def seed(token: str, base_url: str) -> str:
    with _client(base_url, headers={"Authorization": f"token {token}"}) as client:
        me = client.get("/user").raise_for_status().json()
        owner = me["login"]

        client.delete(f"/repos/{owner}/{REPO}")
        repo = client.post(
            "/user/repos",
            json={
                "name": REPO,
                "description": DESCRIPTION,
                "auto_init": True,
                "default_branch": "main",
            },
        )
        repo.raise_for_status()
        default_branch = repo.json().get("default_branch", "main")

        bug = (
            client.post(
                f"/repos/{owner}/{REPO}/labels",
                json={"name": "bug", "color": "#d73a4a"},
            )
            .raise_for_status()
            .json()
        )
        enhancement = (
            client.post(
                f"/repos/{owner}/{REPO}/labels",
                json={"name": "enhancement", "color": "#a2eeef"},
            )
            .raise_for_status()
            .json()
        )
        milestone = (
            client.post(
                f"/repos/{owner}/{REPO}/milestones",
                json={"title": "v1.0", "description": "First stable release"},
            )
            .raise_for_status()
            .json()
        )

        first = (
            client.post(
                f"/repos/{owner}/{REPO}/issues",
                json={
                    "title": "Crash on startup",
                    "body": "The process exits before opening the main window.",
                    "labels": [bug["id"]],
                    "milestone": milestone["id"],
                },
            )
            .raise_for_status()
            .json()
        )
        client.post(
            f"/repos/{owner}/{REPO}/issues",
            json={
                "title": "Add export endpoint",
                "body": "Expose a CSV export over the HTTP API.",
                "labels": [enhancement["id"]],
            },
        ).raise_for_status()

        client.post(
            f"/repos/{owner}/{REPO}/issues/{first['number']}/comments",
            json={"body": "Confirmed on 1.2.3."},
        ).raise_for_status()

        client.post(
            f"/repos/{owner}/{REPO}/branches",
            json={"new_branch_name": "feature-export", "old_ref_name": default_branch},
        ).raise_for_status()
        client.post(
            f"/repos/{owner}/{REPO}/contents/export.py",
            json={
                "content": base64.b64encode(b"def export():\n    return 'csv'\n").decode(),
                "message": "Add export endpoint",
                "branch": "feature-export",
            },
        ).raise_for_status()
        client.post(
            f"/repos/{owner}/{REPO}/pulls",
            json={
                "title": "Add export endpoint",
                "head": "feature-export",
                "base": default_branch,
                "body": "Implements CSV export.",
            },
        ).raise_for_status()

        client.post(
            f"/repos/{owner}/{REPO}/releases",
            json={
                "tag_name": "v1.0.0",
                "name": "v1.0.0",
                "body": "First release of the evaluation fixture.",
            },
        ).raise_for_status()

        return owner


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--print-token",
        action="store_true",
        help="print the access token on the last stdout line",
    )
    args = parser.parse_args()

    base_url = os.environ.get("FORGEJO_URL", "http://localhost:3000")
    token = os.environ.get("FORGEJO_ACCESS_TOKEN", "").strip()
    if not token:
        user = os.environ.get("FORGEJO_ADMIN_USER", "mcp")
        password = os.environ.get("FORGEJO_ADMIN_PASSWORD", "mcp-admin-pass")
        token = create_token(base_url, user, password)

    owner = seed(token, base_url)
    print(f"seeded {owner}/{REPO} on {base_url}")
    if args.print_token:
        print(token)
    return 0


if __name__ == "__main__":
    sys.exit(main())
