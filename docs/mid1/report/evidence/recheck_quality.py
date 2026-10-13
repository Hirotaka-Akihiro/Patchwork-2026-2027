"""Capture real PR and baseline quality command outputs, without inferred outcomes."""

import json
import re
import subprocess
from pathlib import Path

here = Path(__file__).resolve().parent
repo = here.parents[3]
baseline = repo / ".scratch/mid1-report-verification/snapshot"
result = {"checked_on": "2026-10-13", "checks": []}
for label, cwd in (("main_implementation", repo), ("report_baseline_cd3ca9c", baseline)):
    for command in (["pytest", "-q"], ["ruff", "check", "."], ["ruff", "format", "--check", "."], ["pyright"]):
        args = ["uv", "run", "--frozen", "--offline", *command]
        process = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
        output = process.stdout + process.stderr
        record = {"scope": label, "command": args, "exit_code": process.returncode, "output": output}
        if command[0] == "pytest":
            match = re.search(r"(\d+) passed in ([0-9.]+)s", output)
            assert match, output
            record.update(passed=int(match[1]), seconds=float(match[2]))
        result["checks"].append(record)
        print(label, " ".join(command), process.returncode, flush=True)
        assert process.returncode == 0, output
(here / "quality-recheck-2026-10-13.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
