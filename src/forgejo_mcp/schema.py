"""Shared argument schemas for tool registrations.

Keeping descriptions and constraints in one place means the MCP input schema
and the helper signatures cannot drift apart.
"""

from __future__ import annotations

from typing import Annotated

from pydantic import Field

Owner = Annotated[
    str,
    Field(
        description="Repository owner (user or organization login).",
        min_length=1,
        max_length=255,
    ),
]

Repo = Annotated[
    str,
    Field(description="Repository name.", min_length=1, max_length=255),
]

Username = Annotated[
    str,
    Field(description="User login.", min_length=1, max_length=255),
]

Org = Annotated[
    str,
    Field(description="Organization name.", min_length=1, max_length=255),
]

Page = Annotated[
    int,
    Field(description="1-based page number.", ge=1),
]

Limit = Annotated[
    int,
    Field(
        description=(
            "Maximum items to return (default 50). Values above "
            "FORGEJO_MAX_ROWS are clamped to that cap."
        ),
        ge=1,
    ),
]

Index = Annotated[
    int,
    Field(description="Issue or pull request number.", ge=1),
]

CommentId = Annotated[
    int,
    Field(description="Comment id.", ge=1),
]

ReviewId = Annotated[
    int,
    Field(description="Pull request review id.", ge=1),
]

RunId = Annotated[
    int,
    Field(description="Actions workflow run id.", ge=1),
]

ReleaseId = Annotated[
    int,
    Field(description="Release id.", ge=1),
]

LabelId = Annotated[
    int,
    Field(description="Label id.", ge=1),
]

ThreadId = Annotated[
    int,
    Field(description="Notification thread id.", ge=1),
]

FilePath = Annotated[
    str,
    Field(
        description=(
            "Path relative to the repository root (for example "
            "'src/main.py'); do not prefix it with a slash."
        ),
        min_length=1,
    ),
]

RepoPath = Annotated[
    str,
    Field(
        description="Directory path inside the repository, starting with '/'.",
        min_length=1,
    ),
]

Depth = Annotated[
    int,
    Field(
        description="Traversal depth: 0 is the starting directory, -1 is unlimited.",
        ge=-1,
    ),
]

Labels = Annotated[
    str | None,
    Field(description="Comma-separated label names to filter by."),
]

LabelIds = Annotated[
    list[int] | list[str] | None,
    Field(description=("Numeric label IDs. Numeric strings are accepted and coerced to int.")),
]

LabelIdList = Annotated[
    list[int],
    Field(description="Numeric label IDs."),
]

IssueType = Annotated[
    str | None,
    Field(description="Item type filter: 'issues' or 'pulls'."),
]

Branch = Annotated[
    str,
    Field(description="Branch name (for example 'main').", min_length=1, max_length=255),
]

Ref = Annotated[
    str,
    Field(
        description="Branch name, tag name or commit SHA.",
        min_length=1,
        max_length=255,
    ),
]

Sha = Annotated[
    str,
    Field(description="Git object SHA.", min_length=1, max_length=255),
]

TagName = Annotated[
    str,
    Field(description="Tag name (for example 'v1.0.0').", min_length=1, max_length=255),
]

WorkflowId = Annotated[
    str,
    Field(
        description="Workflow file name or id (for example 'ci.yml').",
        min_length=1,
        max_length=255,
    ),
]

Query = Annotated[
    str,
    Field(description="Search query string.", min_length=1),
]

State = Annotated[
    str | None,
    Field(description="Filter by state: 'open', 'closed' or 'all'."),
]

ItemState = Annotated[
    str | None,
    Field(description="New state: 'open' or 'closed'."),
]

Confirm = Annotated[
    bool,
    Field(
        description=("Must be true to perform this destructive or hard-to-reverse operation."),
    ),
]

Base64 = Annotated[
    bool,
    Field(description="Set true when `content` is base64-encoded binary data."),
]

__all__ = [
    "Base64",
    "Branch",
    "CommentId",
    "Confirm",
    "Depth",
    "FilePath",
    "Index",
    "IssueType",
    "ItemState",
    "LabelId",
    "LabelIdList",
    "LabelIds",
    "Labels",
    "Limit",
    "Org",
    "Owner",
    "Page",
    "Query",
    "Ref",
    "ReleaseId",
    "Repo",
    "RepoPath",
    "ReviewId",
    "RunId",
    "Sha",
    "State",
    "TagName",
    "ThreadId",
    "Username",
    "WorkflowId",
]
