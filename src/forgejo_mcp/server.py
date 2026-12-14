"""forgejo-mcp entrypoint: settings, wiring, logging and stdio startup.

Configuration comes exclusively from environment variables; a single HTTP
client serves the process. Read tools register at import; write tools register
only after settings are loaded and only when the process is not read-only.
"""

from __future__ import annotations

import logging
import math
import os
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field

from forgejo_mcp import runtime
from forgejo_mcp._version import __version__
from forgejo_mcp.client import Client, create_transport

_TRUE = {"1", "true", "yes", "on"}
_FALSE = {"0", "false", "no", "off"}

_DEFAULT_TIMEOUT = 30.0
_DEFAULT_MAX_ROWS = runtime.DEFAULT_MAX_ROWS

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Settings:
    """Validated process configuration."""

    url: str
    access_token: str = field(repr=False)
    user_agent: str
    timeout: float
    tls_insecure: bool
    read_only: bool = False
    max_rows: int = _DEFAULT_MAX_ROWS


def env_bool(name: str, env: Mapping[str, str], default: bool) -> bool:
    """Parse a boolean environment variable, failing closed on bad input."""
    raw = env.get(name)
    if raw is None or not raw.strip():
        return default
    value = raw.strip().lower()
    if value in _TRUE:
        return True
    if value in _FALSE:
        return False
    raise RuntimeError(f"Invalid boolean for {name}: {raw!r} (use true/false/1/0/yes/no/on/off)")


def _env_int(name: str, raw: str, *, minimum: int) -> int:
    try:
        value = int(raw)
    except ValueError:
        raise RuntimeError(f"Invalid {name}: {raw!r}") from None
    if value < minimum:
        raise RuntimeError(f"{name} must be >= {minimum}: {value!r}")
    return value


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    """Load and validate settings from a mapping (defaults to ``os.environ``)."""
    env = os.environ if env is None else env

    url = env.get("FORGEJO_URL", "").strip()
    access_token = env.get("FORGEJO_ACCESS_TOKEN", "").strip()
    if not url:
        raise RuntimeError("FORGEJO_URL is required")
    if not access_token:
        raise RuntimeError("FORGEJO_ACCESS_TOKEN is required")

    timeout_raw = env.get("FORGEJO_TIMEOUT", "").strip()
    try:
        timeout = float(timeout_raw) if timeout_raw else _DEFAULT_TIMEOUT
    except ValueError:
        raise RuntimeError(f"Invalid FORGEJO_TIMEOUT: {timeout_raw!r}") from None
    if not math.isfinite(timeout) or timeout <= 0:
        raise RuntimeError(f"FORGEJO_TIMEOUT must be a finite positive number: {timeout_raw!r}")

    max_rows_raw = env.get("FORGEJO_MAX_ROWS", "").strip()
    max_rows = (
        _env_int("FORGEJO_MAX_ROWS", max_rows_raw, minimum=1) if max_rows_raw else _DEFAULT_MAX_ROWS
    )

    return Settings(
        url=url.rstrip("/"),
        access_token=access_token,
        user_agent=env.get("FORGEJO_USER_AGENT", "").strip() or f"forgejo-mcp/{__version__}",
        timeout=timeout,
        tls_insecure=env_bool("FORGEJO_TLS_INSECURE", env, False),
        read_only=env_bool("FORGEJO_READ_ONLY", env, False),
        max_rows=max_rows,
    )


def create_client(settings: Settings) -> Client:
    """Build the production HTTP client from validated settings."""
    verify = not settings.tls_insecure
    return Client(
        base_url=f"{settings.url}/api/v1",
        headers={
            "Authorization": f"token {settings.access_token}",
            "User-Agent": settings.user_agent,
            "Accept": "application/json",
        },
        timeout=settings.timeout,
        verify=verify,
        transport=create_transport(verify=verify),
    )


def register_helpers(read_only: bool) -> None:
    """Apply runtime flags and register write tools unless read-only.

    Read tools register when ``forgejo_mcp.helpers`` is imported. This function
    is deliberately separate from module import so ``FORGEJO_READ_ONLY`` takes
    effect before any write tool reaches the MCP registry.
    """
    runtime.set_read_only(read_only)
    if not read_only:
        from forgejo_mcp import helpers

        helpers.register_writes()


def _configure_logging() -> None:
    handler = logging.StreamHandler(sys.stderr)
    handler.addFilter(runtime._CorrelationFilter())
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s [%(correlation_id)s] %(message)s",
        handlers=[handler],
    )


def main() -> None:
    """Wire the client and run the stdio MCP server."""
    settings = load_settings()
    runtime.set_read_only(settings.read_only)
    runtime.set_max_rows(settings.max_rows)
    _configure_logging()

    runtime.set_client(create_client(settings))
    register_helpers(settings.read_only)

    logger.info(
        "server_start",
        extra={
            "correlation_id": "init",
            "version": __version__,
            "read_only": settings.read_only,
            "max_rows": settings.max_rows,
        },
    )
    runtime.mcp.run(transport="stdio")


# Importing the helper package registers every read tool (and defines the
# write-tool registration functions). It imports ``runtime``, not this module,
# so there is no import cycle.
from forgejo_mcp import helpers  # noqa: E402,F401

# Backwards-compatible re-exports for tests and integrations written against the
# original single-module layout.
from forgejo_mcp.runtime import (  # noqa: E402,F401
    READ_ONLY,
    WRITE_DESTRUCTIVE,
    WRITE_SAFE,
    ForgejoMcpError,
    forgejo_errors,
    get_client,
    mcp,
    set_client,
)

if __name__ == "__main__":
    main()
