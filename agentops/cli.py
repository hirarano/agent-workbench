"""AgentOps command line entry point."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .agent import run_agent
from .trace import Trace


def _write_manifest(runs_dir: Path) -> None:
    files = sorted(p.name for p in runs_dir.glob("run-*.json"))
    (runs_dir / "manifest.json").write_text(
        json.dumps({"runs": files, "latest": files[-1] if files else None}, indent=2),
        encoding="utf-8",
    )


def _cmd_run(args: argparse.Namespace) -> int:
    trace = run_agent(
        scenario=args.scenario,
        workspace_root=args.workspace,
        backend=args.backend,
        model=args.model,
        runs_dir=args.runs_dir,
        max_steps=args.max_steps,
    )
    _write_manifest(Path(args.runs_dir))
    print(json.dumps({
        "run_id": trace.run_id,
        "backend": trace.backend,
        "model": trace.model,
        "steps": len(trace.steps),
        "total_tokens": trace.total_tokens,
        "saved_to": str(Path(args.runs_dir) / f"{trace.run_id}.json"),
    }, indent=2))
    return 0


def _cmd_report(args: argparse.Namespace) -> int:
    runs_dir = Path(args.runs_dir)
    files = sorted(runs_dir.glob("*.json"))
    if not files:
        print("no runs found in", runs_dir)
        return 1
    rows = []
    for path in files:
        data = json.loads(path.read_text(encoding="utf-8"))
        rows.append({
            "run_id": data["run_id"],
            "backend": data["backend"],
            "model": data["model"],
            "steps": len(data["steps"]),
            "total_tokens": data["total_tokens"],
        })
    print(json.dumps(rows, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="agentops", description="AgentOps Lab CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    run_parser = sub.add_parser("run", help="Run the agent on a scenario")
    run_parser.add_argument("--scenario", required=True, help="Free-form scenario description")
    run_parser.add_argument("--workspace", required=True, help="Path the agent will operate on")
    run_parser.add_argument("--backend", default="dryrun", choices=["dryrun", "openai", "anthropic"])
    run_parser.add_argument("--model", default=None)
    run_parser.add_argument("--runs-dir", default="runs")
    run_parser.add_argument("--max-steps", type=int, default=10)
    run_parser.set_defaults(func=_cmd_run)

    report_parser = sub.add_parser("report", help="Summarize stored runs")
    report_parser.add_argument("--runs-dir", default="runs")
    report_parser.set_defaults(func=_cmd_report)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
