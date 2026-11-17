"""Tests for the Patchwork M1+M3 host RPC bridge, container CLI, and mswea_bridge."""

from __future__ import annotations

import ast
import json
import os
import stat
import subprocess
import sys
import threading
import types
from pathlib import Path
from typing import Any

import pytest
from benchmarks.m3_bridge import (
    CONTAINER_CLI_SCRIPT,
    PatchworkM3Worker,
    apply_m3_invisible_edit,
    apply_m3_mutation,
    list_file_nodes,
    write_container_cli,
)
from benchmarks.mswea_bridge import (
    build_m3_instance_template,
    build_parser,
    run_bridge,
)


def test_container_cli_script_is_stdlib_only_and_py311_safe(tmp_path: Path) -> None:
    tree = ast.parse(CONTAINER_CLI_SCRIPT)
    stdlib_allowed = set(sys.stdlib_module_names) | {"__future__"}
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported.add(alias.name.split(".", 1)[0])
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            imported.add(node.module.split(".", 1)[0])
    non_stdlib = imported - stdlib_allowed
    assert not non_stdlib, f"container CLI must stay stdlib-only, found: {non_stdlib}"

    cli_path = tmp_path / "patchwork"
    write_container_cli(cli_path)
    raw = cli_path.read_bytes()
    assert raw.startswith(b"#!/usr/bin/env python3\n")
    assert b"\r\n" not in raw
    if os.name == "posix":
        assert stat.S_IMODE(cli_path.stat().st_mode) & 0o111


def test_list_file_nodes_extracts_imports_and_sorted_symbols() -> None:
    src = (
        "\ufeff"
        '"""Module docstring."""\n'
        "import os\n"
        "from typing import (\n"
        "    Any,\n"
        "    Sequence,\n"
        ")\n"
        "\n"
        "class Box:\n"
        "    def __init__(self, x: int) -> None:\n"
        "        self.x = x\n"
        "\n"
        "    def compute(self) -> int:\n"
        "        import math\n"
        "        return math.floor(self.x)\n"
        "\n"
        "def top_fn(seq: Sequence[Any]) -> int:\n"
        "    return len(seq)\n"
    )
    res = list_file_nodes("/app/pkg/mod.py", src)
    assert res["ok"] is True
    assert res["exit_code"] == 0
    assert res["rel_path"] == "pkg/mod.py"
    assert res["imports"] == [
        {"line": 2, "end_line": 2, "snippet": "import os"},
        {
            "line": 3,
            "end_line": 6,
            "snippet": "from typing import (\n    Any,\n    Sequence,\n)",
        },
    ]
    assert res["nodes"] == [
        {"node_id": "pkg/mod.py#Box", "kind": "class", "start_line": 8, "end_line": 14},
        {"node_id": "pkg/mod.py#Box.__init__", "kind": "function", "start_line": 9, "end_line": 10},
        {"node_id": "pkg/mod.py#Box.compute", "kind": "function", "start_line": 12, "end_line": 14},
        {"node_id": "pkg/mod.py#top_fn", "kind": "function", "start_line": 16, "end_line": 17},
    ]

    bad = list_file_nodes("./pkg/bad.py", "def broken(:\n    pass\n")
    assert bad["ok"] is False
    assert bad["exit_code"] == 2
    assert bad["nodes"] == []
    assert "syntax error" in str(bad["error"]).lower()

    empty = list_file_nodes("pkg/empty.py", "")
    assert empty == {
        "ok": True,
        "exit_code": 0,
        "rel_path": "pkg/empty.py",
        "imports": [],
        "nodes": [],
    }


def test_apply_m3_mutation_module_insert_variants() -> None:
    # 1. Docstring + __future__ + existing import -> inserts after last top-level import
    src_with_imports = (
        '"""Doc."""\n'
        "from __future__ import annotations\n"
        "import os\n"
        "import sys\n"
        "\n"
        "def fn() -> int:\n"
        "    return 1\n"
    )
    res1 = apply_m3_mutation(
        "pkg/mod.py",
        src_with_imports,
        target="pkg/mod.py",
        op="insert_statement",
        position="body_start",
        source="import pathlib",
    )
    assert res1["ok"] is True
    assert res1["applied"] is True
    assert res1["changed"] is True
    assert res1["modified_source"] == (
        '"""Doc."""\n'
        "from __future__ import annotations\n"
        "import os\n"
        "import sys\n"
        "import pathlib\n"
        "\n"
        "def fn() -> int:\n"
        "    return 1\n"
    )

    # 2. Docstring + __future__ only (no other imports) -> preserves __future__ first
    src_future_only = (
        '"""Doc."""\nfrom __future__ import annotations\n\ndef fn() -> int:\n    return 1\n'
    )
    res2 = apply_m3_mutation(
        "pkg/mod.py",
        src_future_only,
        target="pkg/mod.py",
        op="insert_statement",
        position="body_start",
        source="import json",
    )
    assert res2["ok"] is True
    mod2 = str(res2["modified_source"])
    assert mod2.index("from __future__ import annotations") < mod2.index("import json")
    assert mod2.index("import json") < mod2.index("def fn")

    # 3. Docstring + function (no imports at all) -> inserts before first non-docstring stmt
    src_no_imports = '"""Doc."""\n\ndef fn() -> int:\n    return 1\n'
    res3 = apply_m3_mutation(
        "pkg/mod.py",
        src_no_imports,
        target="pkg/mod.py",
        op="insert_statement",
        position="body_start",
        source="import re",
    )
    assert res3["ok"] is True
    mod3 = str(res3["modified_source"])
    assert mod3.index('"""Doc."""') < mod3.index("import re") < mod3.index("def fn")

    # 4. Docstring-only module -> inserts after docstring
    src_doc_only = '"""Only a docstring."""\n'
    res4 = apply_m3_mutation(
        "pkg/mod.py",
        src_doc_only,
        target="pkg/mod.py",
        op="insert_statement",
        position="body_start",
        source="import math",
    )
    assert res4["ok"] is True
    assert res4["modified_source"] == '"""Only a docstring."""\nimport math\n'

    # 5. Completely empty module -> validated directly by compile_gate
    res5 = apply_m3_mutation(
        "pkg/mod.py",
        "",
        target="pkg/mod.py",
        op="insert_statement",
        position="body_start",
        source="import os",
    )
    assert res5["ok"] is True
    assert res5["modified_source"] == "import os\n"

    bad_empty = apply_m3_mutation(
        "pkg/mod.py",
        "",
        target="pkg/mod.py",
        op="insert_statement",
        position="body_start",
        source="return 42",
    )
    assert bad_empty["ok"] is False
    assert bad_empty["gate_rejected"] is True
    assert bad_empty["modified_source"] is None

    # 6. Append at body_end
    res6 = apply_m3_mutation(
        "pkg/mod.py",
        src_no_imports,
        target="pkg/mod.py",
        op="insert_statement",
        position="body_end",
        source="def tail() -> int:\n    return 2",
    )
    assert res6["ok"] is True
    assert str(res6["modified_source"]).endswith("def tail() -> int:\n    return 2\n")

    # 7. Reject non-insert op on module target
    bad_op = apply_m3_mutation(
        "pkg/mod.py",
        src_no_imports,
        target="pkg/mod.py",
        op="replace_body",
        source="pass",
    )
    assert bad_op["ok"] is False
    assert bad_op["exit_code"] == 2


def test_apply_m3_mutation_chaining_autoupgrade_and_gate() -> None:
    initial = (
        "\ufeff"
        "class Math:\r\n"
        "    def first(self, x: int) -> int:\r\n"
        "        return x + 1\r\n"
        "\r\n"
        "    @staticmethod\r\n"
        "    def second(y: int) -> int:\r\n"
        "        return y * 2\r\n"
    )
    # Auto-upgrade replace_body when snippet repeats `def first(` (even with leading comment)
    res1 = apply_m3_mutation(
        "/app/pkg/calc.py",
        initial,
        target="/app/pkg/calc.py#Math.first",
        op="replace_body",
        source=(
            "# updated implementation\n"
            "def first(self, x: int) -> int:\n"
            "    a = x + 10\n"
            "    b = a * 2\n"
            "    return b\n"
        ),
    )
    assert res1["ok"] is True
    assert res1["op"] == "replace_node"
    assert res1["op_requested"] == "replace_body"
    assert res1["normalized_from"] == "replace_body"
    assert res1["resolved_target"] == "pkg/calc.py#Math.first"
    src1 = str(res1["modified_source"])
    assert src1.startswith("\ufeff")
    assert "\r\n" in src1
    assert src1.count("def first(") == 1

    # Chain second edit on shifted `second` without manual span bookkeeping
    res2 = apply_m3_mutation(
        "pkg/calc.py",
        src1,
        target="pkg/calc.py#Math.second",
        op="replace_body",
        source="def helper(v):\n    return v + 3\nreturn helper(y)",
    )
    assert res2["ok"] is True
    assert res2["op"] == "replace_body"
    assert res2["normalized_from"] is None
    src2 = str(res2["modified_source"])
    assert "def helper(v):" in src2
    assert "return helper(y)" in src2

    # Class replace_body -> replace_node auto-upgrade
    res_cls = apply_m3_mutation(
        "pkg/calc.py",
        "class Box:\n    val = 1\n",
        target="pkg/calc.py#Box",
        op="replace_body",
        source="class Box:\n    val = 99\n",
    )
    assert res_cls["ok"] is True
    assert res_cls["op"] == "replace_node"
    assert res_cls["normalized_from"] == "replace_body"
    assert str(res_cls["modified_source"]).count("class Box:") == 1

    # Async function with multiline decorator -> auto-upgrade
    res_async = apply_m3_mutation(
        "pkg/calc.py",
        "async def fetch(x: int) -> int:\n    return x\n",
        target="pkg/calc.py#fetch",
        op="replace_body",
        source=("@dec(\n    a=1,\n)\nasync def fetch(x: int) -> int:\n    return x + 1\n"),
    )
    assert res_async["ok"] is True
    assert res_async["op"] == "replace_node"
    assert res_async["normalized_from"] == "replace_body"
    assert str(res_async["modified_source"]).count("async def fetch(") == 1

    # Compile-gate rejection leaves candidate unapplied
    rejected = apply_m3_mutation(
        "pkg/calc.py",
        src2,
        target="pkg/calc.py#Math.first",
        op="update_signature",
        position="name",
        source="return",
    )
    assert rejected["ok"] is False
    assert rejected["exit_code"] == 2
    assert rejected["applied"] is False
    assert rejected["gate_rejected"] is True
    assert rejected["modified_source"] is None

    # Target not found lists available symbols
    missing = apply_m3_mutation(
        "pkg/calc.py",
        src2,
        target="pkg/calc.py#Math.nope",
        op="replace_body",
        source="return 0",
    )
    assert missing["ok"] is False
    assert missing["exit_code"] == 2
    assert missing["error_kind"] == "target_not_found"
    assert "pkg/calc.py#Math.first" in str(missing["error"])


def test_live_worker_and_container_cli_end_to_end(tmp_path: Path) -> None:
    bridge_dir = tmp_path / "pw"
    repo_dir = tmp_path / "repo"
    pkg_dir = repo_dir / "pkg"
    pkg_dir.mkdir(parents=True)

    calc_file = pkg_dir / "calc.py"
    calc_file.write_text(
        '"""Calc module."""\n'
        "\n"
        "class Calc:\n"
        "    def add(self, a: int, b: int) -> int:\n"
        "        return a + b\n"
        "\n"
        "    def scale(self, x: float) -> int:\n"
        "        old_val = int(x)\n"
        "        temp = old_val * 2\n"
        "        return temp\n",
        encoding="utf-8",
    )

    cli_path = tmp_path / "bin" / "patchwork"
    write_container_cli(cli_path)

    worker = PatchworkM3Worker(bridge_dir)
    thread = threading.Thread(target=worker.serve_forever, daemon=True)
    thread.start()

    try:
        # Wait for worker.ready
        ready_path = bridge_dir / "worker.ready"
        deadline = 5.0
        while not ready_path.is_file() and deadline > 0:
            threading.Event().wait(0.01)
            deadline -= 0.01
        assert ready_path.is_file()

        env = dict(os.environ)
        env["PATCHWORK_BRIDGE_DIR"] = str(bridge_dir)
        env["PATCHWORK_REPO_ROOT"] = str(repo_dir)

        def _run_cli(
            args: list[str],
            *,
            cwd: Path = repo_dir,
            stdin_text: str | None = None,
        ) -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                [sys.executable, str(cli_path), *args],
                cwd=str(cwd),
                env=env,
                input=stdin_text,
                stdin=subprocess.DEVNULL if stdin_text is None else None,
                capture_output=True,
                text=True,
                timeout=15.0,
                check=False,
            )

        # 1. m1 nodes from subdirectory cwd (verifies cwd-aware repo-relative resolution)
        r_nodes = _run_cli(["m1", "nodes", "calc.py"], cwd=pkg_dir)
        assert r_nodes.returncode == 0, r_nodes.stderr
        assert "pkg/calc.py#Calc" in r_nodes.stdout
        assert "pkg/calc.py#Calc.add" in r_nodes.stdout
        assert "pkg/calc.py#Calc.scale" in r_nodes.stdout

        # 2. replace_body with full def header via stdin -> auto-upgrades to replace_node
        r_add = _run_cli(
            ["m3", "mutate", "pkg/calc.py#Calc.add", "--op", "replace_body"],
            stdin_text="def add(self, a: int, b: int) -> int:\n    return a + b + 1\n",
        )
        assert r_add.returncode == 0, r_add.stderr
        assert "M3_APPLIED" in r_add.stdout
        assert "normalized_from=replace_body" in r_add.stdout
        assert calc_file.read_text(encoding="utf-8").count("def add(") == 1
        assert "return a + b + 1" in calc_file.read_text(encoding="utf-8")

        # 3. Module-level import insertion at body_start
        r_imp = _run_cli(
            [
                "m3",
                "mutate",
                "pkg/calc.py",
                "--op",
                "insert_statement",
                "--position",
                "body_start",
            ],
            stdin_text="import math\n",
        )
        assert r_imp.returncode == 0, r_imp.stderr
        assert "import math\n" in calc_file.read_text(encoding="utf-8")

        # 4. Non-TTY no-source operations: rebind_attribute & remove_statement --index 0
        r_rebind = _run_cli(
            [
                "m3",
                "mutate",
                "pkg/calc.py#Calc.scale",
                "--op",
                "rebind_attribute",
                "--old-name",
                "old_val",
                "--new-name",
                "base_val",
            ]
        )
        assert r_rebind.returncode == 0, r_rebind.stderr
        assert "base_val = int(x)" in calc_file.read_text(encoding="utf-8")

        r_rem = _run_cli(
            [
                "m3",
                "mutate",
                "pkg/calc.py#Calc.scale",
                "--op",
                "remove_statement",
                "--index",
                "0",
            ]
        )
        assert r_rem.returncode == 0, r_rem.stderr
        assert "base_val = int(x)" not in calc_file.read_text(encoding="utf-8")

        # 5. Chained edit on shifted Calc.scale after import insertion & statement removal
        r_scale = _run_cli(
            ["m3", "mutate", "pkg/calc.py#Calc.scale", "--op", "replace_body"],
            stdin_text="return math.floor(x * 2)\n",
        )
        assert r_scale.returncode == 0, r_scale.stderr
        # 5b. Explicit `--source -` reading from stdin
        r_dash = _run_cli(
            [
                "m3",
                "mutate",
                "pkg/calc.py#Calc.scale",
                "--op",
                "replace_body",
                "--source",
                "-",
            ],
            stdin_text="return math.ceil(x * 2)\n",
        )
        assert r_dash.returncode == 0, r_dash.stderr
        assert "return math.ceil(x * 2)" in calc_file.read_text(encoding="utf-8")
        snapshot_before_reject = calc_file.read_bytes()

        # 6. Compile-gate rejection preserves disk bytes cleanly
        r_rej = _run_cli(
            [
                "m3",
                "mutate",
                "pkg/calc.py#Calc.add",
                "--op",
                "update_signature",
                "--position",
                "name",
                "--source",
                "return",
            ]
        )
        assert r_rej.returncode == 2
        assert "M3_GATE_REJECTED" in r_rej.stderr
        assert calc_file.read_bytes() == snapshot_before_reject

        # 7. Missing target & transform error leave disk clean
        r_miss = _run_cli(
            [
                "m3",
                "mutate",
                "pkg/calc.py#Calc.nope",
                "--op",
                "replace_body",
                "--source",
                "return 0",
            ]
        )
        assert r_miss.returncode == 2
        assert "M3_ERROR" in r_miss.stderr
        assert calc_file.read_bytes() == snapshot_before_reject

        r_bad = _run_cli(
            [
                "m3",
                "mutate",
                "pkg/calc.py#Calc.add",
                "--op",
                "replace_body",
                "--source",
                "def broken(:",
            ]
        )
        assert r_bad.returncode == 2
        assert "M3_ERROR" in r_bad.stderr
        assert calc_file.read_bytes() == snapshot_before_reject
    finally:
        (bridge_dir / "shutdown").write_text("1\n", encoding="utf-8")
        thread.join(timeout=5.0)
        assert not thread.is_alive()

    telemetry_path = bridge_dir / "telemetry.json"
    assert telemetry_path.is_file()
    telemetry = json.loads(telemetry_path.read_text(encoding="utf-8"))
    assert telemetry["m1_nodes_calls"] == 1
    assert telemetry["m3_mutate_calls"] == 9
    assert telemetry["m3_applied"] == 6
    assert telemetry["m3_changed"] == 6
    assert telemetry["m3_gate_rejections"] == 1
    assert telemetry["m3_target_not_found"] == 1
    assert telemetry["m3_transform_errors"] == 1
    assert len(telemetry["events"]) == 10
    for ev in telemetry["events"]:
        assert "source" not in ev
        assert "modified_source" not in ev
        assert "modified_b64" not in ev


def test_build_m3_instance_template_replaces_only_sed_block() -> None:
    sample_base = (
        "Please solve this issue: {{task}}\n\n"
        "### Create a new file:\n\n"
        "```bash\ncat <<'EOF' > newfile.py\nprint(1)\nEOF\n```\n\n"
        "### Edit files with sed:\n\n"
        "```bash\nsed -i 's/a/b/g' file.py\n```\n\n"
        "### View file content:\n\n"
        "```bash\nnl -ba file.py\n```\n"
    )
    m3_tpl = build_m3_instance_template(sample_base)
    assert "### Edit files with sed:" not in m3_tpl
    assert "sed -i 's/a/b/g'" not in m3_tpl
    assert "### Create a new file:" in m3_tpl
    assert "### View file content:\n\n```bash\nnl -ba file.py\n```" in m3_tpl
    assert "### Edit Python AST nodes with Patchwork M3:" in m3_tpl
    assert "patchwork m1 nodes path/to/file.py" in m3_tpl
    assert "patchwork m3 mutate path/to/file.py#Class.method --op replace_node <<'EOF'" in m3_tpl
    assert (
        "patchwork m3 mutate path/to/file.py --op insert_statement --position body_start <<'EOF'"
        in m3_tpl
    )
    assert "AST-scoped and compile-checked" in m3_tpl

    with pytest.raises(ValueError, match="### Edit files with sed:"):
        build_m3_instance_template("no sed marker\n### View file content:\n")
    with pytest.raises(ValueError, match="### View file content:"):
        build_m3_instance_template("### Edit files with sed:\nno view marker\n")


def test_mswea_bridge_e0_vs_e1_matched_wiring(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    mini_config = {
        "agent": {
            "system_template": "SYS_PROMPT_EXACT",
            "instance_template": (
                "Intro {{task}}\n\n"
                "### Edit files with sed:\n\n"
                "```bash\nsed -i 's/x/y/' f.py\n```\n\n"
                "### View file content:\n\n"
                "```bash\nnl -ba f.py\n```\n"
            ),
            "step_limit": 0,
            "cost_limit": 3.0,
            "mode": "confirm",
        },
        "environment": {"env": {"PAGER": "cat"}},
        "model": {"model_kwargs": {"drop_params": True}},
    }

    captured: list[dict[str, Any]] = []

    class FakeEnvConfig:
        def __init__(self, cwd: str, env: dict[str, str]) -> None:
            self.cwd = cwd
            self.env = env

    class FakeDockerEnvironment:
        def __init__(self, **kwargs: Any) -> None:
            self.kwargs = kwargs
            self.config = FakeEnvConfig(cwd=kwargs["cwd"], env=dict(kwargs["env"]))
            self.commands: list[str] = []
            self.cleaned = False
            self.saw_bridge_files_during_run = False
            captured.append({"env": self, "init_kwargs": kwargs})

        def execute(self, action: dict[str, Any]) -> dict[str, Any]:
            cmd = str(action["command"])
            self.commands.append(cmd)
            if "pwd" in cmd:
                return {"output": "/app\n", "returncode": 0}
            if "cp /pw/patchwork" in cmd:
                mount_spec = next(a for a in self.kwargs["run_args"] if a.endswith(":/pw"))
                host_dir = Path(mount_spec.removesuffix(":/pw"))
                self.saw_bridge_files_during_run = (host_dir / "patchwork").is_file() and (
                    host_dir / "worker.ready"
                ).is_file()
                return {"output": "", "returncode": 0}
            if "git diff --cached" in cmd:
                return {"output": "diff --git a/x.py b/x.py\n", "returncode": 0}
            return {"output": "", "returncode": 0}

        def cleanup(self) -> None:
            self.cleaned = True

    class FakeDefaultAgent:
        def __init__(self, model: Any, env: Any, **agent_cfg: Any) -> None:
            self.model = model
            self.env = env
            self.agent_cfg = agent_cfg
            self.n_calls = 1
            self.messages: list[dict[str, Any]] = [
                {
                    "role": "assistant",
                    "extra": {
                        "response": {
                            "id": "r1",
                            "usage": {
                                "prompt_tokens": 10,
                                "completion_tokens": 5,
                                "total_tokens": 15,
                            },
                        }
                    },
                }
            ]
            captured[-1]["agent_cfg"] = agent_cfg

        def run(self, instruction: str) -> dict[str, Any]:
            # If E=1 bridge mount is active, exercise live RPC against the spawned worker.
            mount = next(
                (a for a in self.env.kwargs["run_args"] if str(a).endswith(":/pw")),
                None,
            )
            if mount is not None:
                host_dir = Path(str(mount).removesuffix(":/pw"))
                fake_repo = tmp_path / "fake_app"
                fake_repo.mkdir(exist_ok=True)
                sample_py = fake_repo / "mod.py"
                sample_py.write_text("def f(x: int) -> int:\n    return x\n", encoding="utf-8")
                rpc_env = dict(os.environ)
                rpc_env["PATCHWORK_BRIDGE_DIR"] = str(host_dir)
                rpc_env["PATCHWORK_REPO_ROOT"] = str(fake_repo)
                cli_bin = host_dir / "patchwork"
                r1 = subprocess.run(
                    [sys.executable, str(cli_bin), "m1", "nodes", "mod.py"],
                    cwd=str(fake_repo),
                    env=rpc_env,
                    capture_output=True,
                    text=True,
                    timeout=10.0,
                    check=True,
                )
                assert "mod.py#f" in r1.stdout
                subprocess.run(
                    [
                        sys.executable,
                        str(cli_bin),
                        "m3",
                        "mutate",
                        "mod.py#f",
                        "--op",
                        "replace_body",
                        "--source",
                        "return x + 42",
                    ],
                    cwd=str(fake_repo),
                    env=rpc_env,
                    capture_output=True,
                    text=True,
                    timeout=10.0,
                    check=True,
                )
                assert "return x + 42" in sample_py.read_text(encoding="utf-8")
            return {"exit_status": "Submitted"}

    fake_yaml = types.ModuleType("yaml")
    fake_yaml.safe_load = lambda _text: mini_config  # type: ignore[attr-defined]

    fake_cfg_path = tmp_path / "mini.yaml"
    fake_cfg_path.write_text("placeholder", encoding="utf-8")
    fake_config_mod = types.ModuleType("minisweagent.config")
    fake_config_mod.get_config_path = lambda _name: fake_cfg_path  # type: ignore[attr-defined]

    fake_agents_def = types.ModuleType("minisweagent.agents.default")
    fake_agents_def.DefaultAgent = FakeDefaultAgent  # type: ignore[attr-defined]

    fake_envs_docker = types.ModuleType("minisweagent.environments.docker")
    fake_envs_docker.DockerEnvironment = FakeDockerEnvironment  # type: ignore[attr-defined]

    fake_models_litellm = types.ModuleType("minisweagent.models.litellm_model")
    fake_models_litellm.LitellmModel = lambda **kw: kw  # type: ignore[attr-defined]

    for mod_name, mod_obj in (
        ("yaml", fake_yaml),
        ("minisweagent", types.ModuleType("minisweagent")),
        ("minisweagent.config", fake_config_mod),
        ("minisweagent.agents", types.ModuleType("minisweagent.agents")),
        ("minisweagent.agents.default", fake_agents_def),
        ("minisweagent.environments", types.ModuleType("minisweagent.environments")),
        ("minisweagent.environments.docker", fake_envs_docker),
        ("minisweagent.models", types.ModuleType("minisweagent.models")),
        ("minisweagent.models.litellm_model", fake_models_litellm),
    ):
        monkeypatch.setitem(sys.modules, mod_name, mod_obj)

    inst_file = tmp_path / "inst.md"
    inst_file.write_text("Fix bug in x.py", encoding="utf-8")
    out_file = tmp_path / "out.json"

    # E=0 baseline
    args_e0 = build_parser().parse_args(
        ["--image", "img:v2", "--instruction-file", str(inst_file), "--out", str(out_file)]
    )
    assert args_e0.enable_m3 is False
    res_e0 = run_bridge(args_e0)
    assert res_e0["m3_bridge_telemetry"] is None
    assert captured[0]["agent_cfg"]["system_template"] == "SYS_PROMPT_EXACT"
    assert (
        captured[0]["agent_cfg"]["instance_template"] == mini_config["agent"]["instance_template"]
    )
    assert not any(a.endswith(":/pw") for a in captured[0]["init_kwargs"]["run_args"])
    assert captured[0]["env"].cleaned is True

    # E=1 M3 enabled (real worker subprocess when .venv/bin/python exists)
    repo_root = Path(__file__).resolve().parents[1]
    venv_py = repo_root / ".venv" / "bin" / "python"
    if not venv_py.is_file():
        pytest.skip(".venv/bin/python not present on this host")

    args_e1 = build_parser().parse_args(
        [
            "--image",
            "img:v2",
            "--instruction-file",
            str(inst_file),
            "--out",
            str(out_file),
            "--enable-m3",
        ]
    )
    assert args_e1.enable_m3 is True
    res_e1 = run_bridge(args_e1)
    inst_tpl_e1 = captured[1]["agent_cfg"]["instance_template"]
    assert captured[1]["agent_cfg"]["system_template"] == "SYS_PROMPT_EXACT"
    assert "Edit Python AST nodes with Patchwork M3" in inst_tpl_e1
    assert "### Edit files with sed:" not in inst_tpl_e1
    assert any(a.endswith(":/pw") for a in captured[1]["init_kwargs"]["run_args"])
    assert captured[1]["env"].config.env["PATCHWORK_BRIDGE_DIR"] == "/pw"
    assert captured[1]["env"].config.env["PATCHWORK_REPO_ROOT"] == "/app"
    assert captured[1]["env"].saw_bridge_files_during_run is True
    assert captured[1]["env"].cleaned is True

    mount_arg = next(a for a in captured[1]["init_kwargs"]["run_args"] if a.endswith(":/pw"))
    host_bridge_dir = Path(mount_arg.removesuffix(":/pw"))
    assert not host_bridge_dir.exists(), "bridge temp dir should be removed in finally"

    telemetry = res_e1["m3_bridge_telemetry"]
    assert isinstance(telemetry, dict)
    assert telemetry["m1_nodes_calls"] == 1
    assert telemetry["m3_mutate_calls"] == 1
    assert telemetry["m3_applied"] == 1
    assert telemetry["m3_changed"] == 1


def test_apply_m3_invisible_edit_castor_gate() -> None:
    src = "def add(x: int, y: int) -> int:\n    return x + y\n"

    # 1. Clean in-memory edit passes compile gate
    res_ok = apply_m3_invisible_edit(
        "math_utils.py",
        src,
        old_str="return x + y",
        new_str="return (x + y) * 2",
    )
    assert res_ok["ok"] is True
    assert res_ok["gate_rejected"] is False
    assert res_ok["changed"] is True
    assert "return (x + y) * 2" in str(res_ok["modified_source"])
    assert "+    return (x + y) * 2" in res_ok["diff"]

    # 2. In-memory edit with syntax error is rejected by compile gate (zero disk write)
    res_bad = apply_m3_invisible_edit(
        "math_utils.py",
        src,
        old_str="return x + y",
        new_str="return (x +",
    )
    assert res_bad["ok"] is False
    assert res_bad["gate_rejected"] is True
    assert res_bad["modified_source"] is None
    assert "SyntaxValidationError" in res_bad["error"]

    # 3. Target not found
    res_miss = apply_m3_invisible_edit(
        "math_utils.py",
        src,
        old_str="non_existent_symbol",
        new_str="anything",
    )
    assert res_miss["ok"] is False
    assert res_miss["error_kind"] == "target_not_found"

    # 4. Ambiguous target (occurs multiple times, replace_all=False)
    repeat_src = "val = 1\nval = 1\n"
    res_ambig = apply_m3_invisible_edit(
        "constants.py",
        repeat_src,
        old_str="val = 1",
        new_str="val = 2",
        replace_all=False,
    )
    assert res_ambig["ok"] is False
    assert res_ambig["error_kind"] == "ambiguous_target"

    # 5. Replace all succeeds
    res_all = apply_m3_invisible_edit(
        "constants.py",
        repeat_src,
        old_str="val = 1",
        new_str="val = 2",
        replace_all=True,
    )
    assert res_all["ok"] is True
    assert str(res_all["modified_source"]) == "val = 2\nval = 2\n"

    # 6. Empty old_str is rejected safely (never inserts between every char)
    res_empty = apply_m3_invisible_edit(
        "constants.py",
        repeat_src,
        old_str="",
        new_str="x",
        replace_all=True,
    )
    assert res_empty["ok"] is False
    assert res_empty["error_kind"] == "invalid_target"

    # 7. CRLF file edited with LF snippet preserves CRLF
    crlf_src = "def f():\r\n    return 1\r\n"
    res_crlf = apply_m3_invisible_edit(
        "win.py",
        crlf_src,
        old_str="def f():\n    return 1",
        new_str="def f():\n    return 2",
    )
    assert res_crlf["ok"] is True
    assert str(res_crlf["modified_source"]) == "def f():\r\n    return 2\r\n"


def test_patchwork_edit_cli_at_file_decorator_and_dotdir(tmp_path: Path) -> None:
    bridge_dir = tmp_path / "pw"
    repo_dir = tmp_path / "repo"
    dot_dir = repo_dir / ".github"
    dot_dir.mkdir(parents=True)

    target_file = dot_dir / "check.py"
    target_file.write_text(
        "class Helper:\n    @staticmethod\n    def run():\n        return 1\n",
        encoding="utf-8",
    )
    old_tmp = tmp_path / "old.py"
    new_tmp = tmp_path / "new.py"
    old_tmp.write_text("    def run():\n        return 1\n", encoding="utf-8")
    new_tmp.write_text("    def run():\n        return 42\n", encoding="utf-8")

    cli_path = tmp_path / "bin" / "patchwork"
    write_container_cli(cli_path)

    worker = PatchworkM3Worker(bridge_dir)
    thread = threading.Thread(target=worker.serve_forever, daemon=True)
    thread.start()
    try:
        ready_path = bridge_dir / "worker.ready"
        for _ in range(500):
            if ready_path.is_file():
                break
            threading.Event().wait(0.01)
        assert ready_path.is_file()

        env = dict(os.environ)
        env["PATCHWORK_BRIDGE_DIR"] = str(bridge_dir)
        env["PATCHWORK_REPO_ROOT"] = str(repo_dir)

        def _run_cli(args: list[str]) -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                [sys.executable, str(cli_path), *args],
                cwd=str(repo_dir),
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=15.0,
                check=False,
            )

        # 1. @file indirection on a dotdir file (.github/check.py)
        r_at = _run_cli(
            [
                "edit",
                ".github/check.py",
                "--old",
                f"@{old_tmp}",
                "--new",
                f"@{new_tmp}",
            ]
        )
        assert r_at.returncode == 0, r_at.stderr
        assert "M3_EDIT_APPLIED target=.github/check.py" in r_at.stdout
        assert "return 42" in target_file.read_text(encoding="utf-8")

        # 2. Python @decorator literal in --old works without treating @staticmethod as a file
        r_dec = _run_cli(
            [
                "edit",
                ".github/check.py",
                "--old",
                "@staticmethod\n    def run():",
                "--new",
                "@classmethod\n    def run(cls):",
            ]
        )
        assert r_dec.returncode == 0, r_dec.stderr
        assert "@classmethod\n    def run(cls):" in target_file.read_text(encoding="utf-8")

        # 3. Missing @/path raises FileNotFoundError cleanly instead of target_not_found
        r_missing_at = _run_cli(
            [
                "edit",
                ".github/check.py",
                "--old",
                "@/tmp/definitely_missing_12345.py",
                "--new",
                "x",
            ]
        )
        assert r_missing_at.returncode == 2
        assert "source file not found" in r_missing_at.stderr
    finally:
        (bridge_dir / "shutdown").write_text("stop\n", encoding="utf-8")
        thread.join(timeout=5.0)
