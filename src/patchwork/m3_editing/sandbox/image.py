"""Docker daemon availability and sandbox image lifecycle management."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

DEFAULT_SANDBOX_IMAGE = "patchwork-sandbox:final1"


def _default_repo_root() -> Path:
    return Path(__file__).resolve().parents[4]


def is_docker_available(timeout_s: float = 10.0) -> tuple[bool, str]:
    """Check whether the Docker CLI and daemon are reachable.

    Returns ``(available, detail)`` without raising on missing binaries,
    unreachable daemons, or timeouts.
    """
    docker_bin = shutil.which("docker")
    if docker_bin is None:
        return False, "docker CLI not found in PATH"
    try:
        proc = subprocess.run(
            [docker_bin, "info", "--format", "{{.ServerVersion}}"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_s,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, f"docker info failed: {exc}"
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or f"exit code {proc.returncode}").strip()
        return False, f"docker daemon unavailable: {detail}"
    version = proc.stdout.strip() or "unknown"
    return True, f"docker {version}"


def ensure_sandbox_image(
    tag: str = DEFAULT_SANDBOX_IMAGE,
    repo_root: Path | None = None,
    timeout_s: float = 600.0,
) -> tuple[bool, str]:
    """Ensure ``tag`` exists locally, building it from the M3 Dockerfile if missing."""
    available, detail = is_docker_available()
    if not available:
        return False, detail

    docker_bin = shutil.which("docker")
    if docker_bin is None:
        return False, "docker CLI not found in PATH"

    try:
        inspect_proc = subprocess.run(
            [docker_bin, "image", "inspect", tag],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15.0,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, f"docker image inspect failed: {exc}"
    if inspect_proc.returncode == 0:
        return True, f"image present: {tag}"

    root = (repo_root or _default_repo_root()).resolve()
    dockerfile = root / "src" / "patchwork" / "m3_editing" / "sandbox" / "Dockerfile"
    if not dockerfile.is_file():
        return False, f"Dockerfile not found: {dockerfile}"

    try:
        build_proc = subprocess.run(
            [docker_bin, "build", "-f", str(dockerfile), "-t", tag, str(root)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_s,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, f"docker build failed: {exc}"
    if build_proc.returncode != 0:
        err = (
            build_proc.stderr or build_proc.stdout or f"exit code {build_proc.returncode}"
        ).strip()
        return False, f"docker build failed ({tag}): {err[-1000:]}"
    return True, f"built image: {tag}"
