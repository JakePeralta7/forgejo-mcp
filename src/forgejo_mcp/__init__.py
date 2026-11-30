"""forgejo-mcp: an MCP server (stdio) for the Forgejo REST API."""

from __future__ import annotations

from forgejo_mcp._version import __version__
from forgejo_mcp.server import main

__all__ = ["__version__", "main"]
