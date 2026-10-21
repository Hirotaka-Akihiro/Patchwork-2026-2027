"""Record current locked-environment quality checks without changing dependencies."""

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

here = Path(__file__).resolve().parent
repo = here.parents[3]
checks = []
for args in (
    ["ruff", "check"],
    ["ruff", "format", "--check"],
    ["pyright"],
    ["pytest", "-q"],
):
    command = ["uv", "run", "--frozen", "--offline", *args]
    result = subprocess.run(command, cwd=repo, capture_output=True, text=True)
    checks.append(
        {
            "command": command,
            "exit_code": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
        }
    )
    print(args, result.returncode, result.stdout[-500:], flush=True)
(here / "quality-teacher-review.json").write_text(
    json.dumps({"generated_utc": datetime.now(UTC).isoformat(), "checks": checks}, indent=2) + "\n",
    encoding="utf-8",
)
assert all(c["exit_code"] == 0 for c in checks)
