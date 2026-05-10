"""End-to-end agent run on the example checkout codebase."""

from __future__ import annotations

import shutil
from pathlib import Path

from agentops.agent import run_agent

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "checkout"


def _clone_example(tmp_path: Path) -> Path:
    target = tmp_path / "checkout"
    shutil.copytree(EXAMPLE, target)
    return target


def test_dryrun_agent_refactors_example(tmp_path):
    workspace = _clone_example(tmp_path)
    runs_dir = tmp_path / "runs"
    trace = run_agent(
        scenario="Refactor duplicated coupon validation",
        workspace_root=str(workspace),
        backend="dryrun",
        runs_dir=str(runs_dir),
    )

    assert trace.backend == "dryrun"
    assert trace.total_tokens > 0
    assert (workspace / "coupon_validator.py").exists()

    saved = list(runs_dir.glob("*.json"))
    assert len(saved) == 1


def test_existing_tests_still_pass_after_refactor(tmp_path):
    workspace = _clone_example(tmp_path)
    run_agent(
        scenario="Refactor duplicated coupon validation",
        workspace_root=str(workspace),
        backend="dryrun",
        runs_dir=str(tmp_path / "runs"),
    )
    import subprocess
    result = subprocess.run(
        ["python3", "-m", "pytest", "-q", "tests"],
        cwd=workspace,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
