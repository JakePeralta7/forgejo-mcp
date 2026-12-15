"""Static integrity tests for .github/workflows/release.yml.

PyYAML is not a direct dependency of this repo (checked pyproject.toml and
the venv), so the workflow-shape tests assert on the workflow text directly
rather than parsing YAML. Keep them dependency-free. The gate script itself
is also exercised against a stubbed docker CLI (3 branches) where a POSIX
bash is available.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RELEASE = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")

EXPECTED_PINS = {
    "actions/checkout": "3d3c42e5aac5ba805825da76410c181273ba90b1",
    "astral-sh/setup-uv": "37802adc94f370d6bfd71619e3f0bf239e1f3b78",
    "docker/setup-buildx-action": "f87e5991a6d7451dcb8d9637bfbc97413f497069",
    "docker/login-action": "8aa5831fb8d48d8f76594c7ddde61ae58019f550",
    "docker/build-push-action": "c3c9e263c25d99ce0380d002d59b67737d91b0dc",
}
_USES = re.compile(r"uses:\s+(\S+)")
_SHA_PIN = re.compile(r"^[0-9a-f]{40}$")


def _job_block(job: str) -> str:
    """Return the lines of one job under jobs: (2-space indent)."""
    lines = RELEASE.splitlines()
    start = next(i for i, line in enumerate(lines) if line == f"  {job}:")
    end = len(lines)
    for i in range(start + 1, len(lines)):
        if re.match(r"^  [A-Za-z][\w-]*:\s*$", lines[i]):
            end = i
            break
    return "\n".join(lines[start:end])


def _job_permissions(job: str) -> dict[str, str]:
    block = _job_block(job)
    match = re.search(r"^    permissions:\n((?:^      [\w-]+: [\w]+\n?)+)", block, re.MULTILINE)
    assert match is not None, f"{job} job has no permissions block"
    permissions: dict[str, str] = {}
    for line in match.group(1).splitlines():
        key, _, value = line.strip().partition(": ")
        permissions[key] = value.strip()
    return permissions


def test_every_action_is_sha_pinned() -> None:
    uses = _USES.findall(RELEASE)
    assert uses, "release.yml has no uses: entries"
    for ref in uses:
        action, _, pin = ref.partition("@")
        assert _SHA_PIN.fullmatch(pin), f"{action} is not pinned to a 40-hex SHA: {ref}"


def test_uses_occurrence_count() -> None:
    # checkout (test + docker) + setup-uv + buildx + login + build-push.
    assert len(_USES.findall(RELEASE)) == 6


def test_action_pins_match_the_template() -> None:
    refs = _USES.findall(RELEASE)
    assert {ref.partition("@")[0] for ref in refs} == set(EXPECTED_PINS)
    # Per-occurrence: every uses: line (checkout appears in both jobs)
    # must carry the template SHA for that action, not just one of them.
    for ref in refs:
        action, _, pin = ref.partition("@")
        assert pin == EXPECTED_PINS[action], f"{action} pin drifted from template: {ref}"


def test_no_workflow_level_permissions() -> None:
    head = RELEASE.split("jobs:", 1)[0]
    assert not re.search(r"^permissions:", head, re.MULTILINE)


def test_no_contents_write_anywhere() -> None:
    assert not re.search(r"contents:\s*write", RELEASE)


def test_job_permissions_are_least_privilege() -> None:
    assert _job_permissions("test") == {"contents": "read"}
    assert _job_permissions("docker") == {
        "contents": "read",
        "packages": "write",
        "id-token": "write",
    }


def test_publish_is_not_cancellable_and_jobs_time_out() -> None:
    assert re.search(r"^  cancel-in-progress:\s*false\s*$", RELEASE, re.MULTILINE)
    assert "timeout-minutes: 15" in _job_block("test")
    assert "timeout-minutes: 20" in _job_block("docker")


def test_sbom_and_provenance_attestations_enabled() -> None:
    assert re.search(r"^\s+sbom:\s*true\s*$", RELEASE, re.MULTILINE)
    assert re.search(r"^\s+provenance:\s*true\s*$", RELEASE, re.MULTILINE)


def test_immutable_version_tag_gate_between_login_and_build() -> None:
    login_at = RELEASE.index("docker/login-action@")
    gate_at = RELEASE.index("docker buildx imagetools inspect")
    build_at = RELEASE.index("docker/build-push-action@")
    assert login_at < gate_at < build_at
    gate = RELEASE[login_at:build_at]
    assert "${{ steps.meta.outputs.version }}" in gate
    assert "${{ steps.meta.outputs.image }}" in gate
    assert "::error::" in gate
    assert "exit 1" in gate
    # The floating :latest tag is retained by design.
    assert ":latest" in RELEASE


def test_immutable_version_tag_gate_fails_closed() -> None:
    login_at = RELEASE.index("docker/login-action@")
    build_at = RELEASE.index("docker/build-push-action@")
    gate = RELEASE[login_at:build_at]
    # stderr is captured to a file, never discarded to /dev/null.
    assert "mktemp" in gate
    assert '2>"$err_file"' in gate
    assert ">/dev/null 2>&1" not in gate
    # Success => tag exists: that branch still errors before the elif.
    inspect_at = gate.index("docker buildx imagetools inspect")
    elif_at = gate.index("elif grep")
    else_at = gate.index("else")
    already_at = gate.index("already exists")
    assert inspect_at < already_at < elif_at
    # Success-branch isolation: exit 1 occurs between the already-exists
    # text and the elif grep, so the exists branch cannot fall through.
    success_branch = gate[already_at:elif_at]
    assert "exit 1" in success_branch
    assert already_at < gate.index("exit 1", already_at) < elif_at
    # Only recognised not-found evidence proceeds (buildx "not found",
    # registry MANIFEST_UNKNOWN, HTTP 404).
    assert re.search(r"grep -Eiq 'not found|manifest unknown|404'", gate)
    assert elif_at < else_at
    # Fail-closed else branch: print captured stderr and abort.
    else_branch = gate[else_at:]
    assert "could not verify tag absence" in else_branch
    assert 'cat "$err_file"' in else_branch
    assert "::error::" in else_branch
    assert "exit 1" in else_branch


_BASH = shutil.which("bash")
# The stub exercise needs a POSIX bash that can address the temp dir; on
# Windows `bash` resolves to WSL, which cannot, so it runs in CI only.
requires_posix_bash = pytest.mark.skipif(
    _BASH is None or sys.platform.startswith("win"),
    reason="stubbed-docker gate exercise needs a POSIX bash (CI ubuntu)",
)

_STUB_DOCKER = """#!/bin/sh
# Stub for `docker buildx imagetools inspect <image>`, driven by STUB_MODE.
case "$STUB_MODE" in
  exists)
    exit 0
    ;;
  notfound)
    echo "ERROR: 404 Not Found; manifest unknown" >&2
    exit 1
    ;;
  *)
    echo "denied: requested access to the resource is denied" >&2
    exit 1
    ;;
esac
"""


def _gate_script() -> str:
    """Extract the gate run block with the GH expressions resolved."""
    lines = RELEASE.splitlines()
    start = next(
        i for i, line in enumerate(lines) if "Refuse to overwrite an immutable version tag" in line
    )
    run_at = next(i for i in range(start, len(lines)) if lines[i].strip() == "run: |")
    body: list[str] = []
    for line in lines[run_at + 1 :]:
        if not line.strip():
            body.append("")
            continue
        indent = len(line) - len(line.lstrip(" "))
        if indent < 10:
            break
        body.append(line[10:])
    version: str = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"][
        "version"
    ]
    return (
        "\n".join(body)
        .replace("${{ env.REGISTRY }}", "ghcr.io")
        .replace("${{ steps.meta.outputs.image }}", "jakeperalta7/forgejo-mcp")
        .replace("${{ steps.meta.outputs.version }}", version)
    )


def _run_gate(tmp_path: Path, mode: str) -> subprocess.CompletedProcess[str]:
    stub_dir = tmp_path / "bin"
    stub_dir.mkdir()
    docker = stub_dir / "docker"
    docker.write_text(_STUB_DOCKER, encoding="utf-8")
    docker.chmod(0o755)
    gate = tmp_path / "gate.sh"
    gate.write_text(_gate_script(), encoding="utf-8")
    env = {
        **os.environ,
        "PATH": os.pathsep.join([str(stub_dir), os.environ.get("PATH", "")]),
        "STUB_MODE": mode,
    }
    assert _BASH is not None
    return subprocess.run(
        [_BASH, str(gate)],
        capture_output=True,
        text=True,
        env=env,
        cwd=tmp_path,
        timeout=30,
        check=False,
    )


@requires_posix_bash
def test_gate_proceeds_when_tag_absent(tmp_path: Path) -> None:
    result = _run_gate(tmp_path, "notfound")
    assert result.returncode == 0
    assert "not found; proceeding" in result.stdout
    assert "ghcr.io/jakeperalta7/forgejo-mcp:" in result.stdout


@requires_posix_bash
def test_gate_refuses_when_tag_exists(tmp_path: Path) -> None:
    result = _run_gate(tmp_path, "exists")
    assert result.returncode == 1
    assert "already exists" in result.stdout


@requires_posix_bash
def test_gate_fails_closed_on_unrecognised_error(tmp_path: Path) -> None:
    result = _run_gate(tmp_path, "denied")
    assert result.returncode == 1
    assert "could not verify tag absence" in result.stdout
    # Captured stderr is surfaced, proving the mktemp + cat path ran.
    assert "denied: requested access" in result.stdout
