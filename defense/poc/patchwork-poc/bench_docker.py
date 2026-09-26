"""
bench_docker.py
Optional pillar: measure a minimal Docker container spin-up with a memory
limit and network disabled (the same isolation profile Patchwork's M5
sandbox uses: 4GB cgroups, --network none).

Honesty rule: if Docker is absent or the daemon is not running, the result
is status="unavailable" with a reason -- numbers are NEVER fabricated.

Usage:
    python bench_docker.py
"""
import json
import shutil
import subprocess
import time

IMAGE = "alpine:3.20"
MEMORY_LIMIT = "4g"
CMD = ["echo", "patchwork-sandbox-ok"]


def _run(cmd, timeout=120):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def run_bench():
    # 1. Is the docker CLI present?
    if shutil.which("docker") is None:
        return {"status": "unavailable", "reason": "docker CLI not found on PATH"}

    ver = _run(["docker", "--version"])
    docker_version = ver.stdout.strip() if ver.returncode == 0 else None

    # 2. Is the daemon reachable?
    info = _run(["docker", "info"])
    if info.returncode != 0:
        return {
            "status": "unavailable",
            "reason": "docker daemon not running / not reachable",
            "docker_version": docker_version,
        }

    # 3. Ensure a minimal image is available (pull only if absent).
    images = _run(["docker", "images", "-q", IMAGE])
    if not images.stdout.strip():
        pull = _run(["docker", "pull", IMAGE], timeout=300)
        if pull.returncode != 0:
            return {
                "status": "unavailable",
                "reason": f"could not pull {IMAGE}: {pull.stderr.strip()[:200]}",
                "docker_version": docker_version,
            }

    # 4. Time a minimal container spin-up: memory-limited, network disabled.
    t0 = time.perf_counter()
    run = _run(
        [
            "docker", "run", "--rm",
            "--memory", MEMORY_LIMIT,
            "--network", "none",
            IMAGE, *CMD,
        ],
        timeout=120,
    )
    spinup_ms = (time.perf_counter() - t0) * 1000.0

    if run.returncode != 0:
        return {
            "status": "unavailable",
            "reason": f"container run failed: {run.stderr.strip()[:200]}",
            "docker_version": docker_version,
        }

    return {
        "status": "measured",
        "docker_version": docker_version,
        "image": IMAGE,
        "memory_limit": MEMORY_LIMIT,
        "network": "none",
        "spinup_ms": round(spinup_ms, 1),
        "container_output": run.stdout.strip(),
    }


if __name__ == "__main__":
    print(json.dumps(run_bench(), indent=2))
