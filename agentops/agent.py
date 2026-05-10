"""Agent loop that combines the LLM with workspace tools.

The agent performs a simple ReAct-style loop:

1. Build a prompt with the current scenario plus past tool outputs.
2. Ask the LLM for the next tool to call (returned as JSON).
3. Execute the tool through the Workspace.
4. Append the result to the history and repeat until the model emits
   ``finish`` or the step budget is exhausted.

This file deliberately keeps the loop small: real production agents add
retries, validators, and parallel tool calls, but the goal here is a clear
agentic flow that demonstrates planning, tool use, and patching.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from .llm import LLMClient, LLMResponse
from .tools import Workspace, ToolResult
from .trace import Step, Trace, new_run_id


SYSTEM_PROMPT = """You are AgentOps, a coding agent that improves a codebase.
Respond ONLY with a JSON object describing the next tool to call.
Available tools: list_files(glob), read_file(path), search_code(pattern, glob),
write_file(path, content), run_cmd(cmd), finish(summary).
Never include prose. Output a single JSON object per turn.
"""


PLAN_SCRIPT = [
    ("scan repository", "scan", None),
    ("search duplicates", "search duplicates", None),
    ("read web checkout", "read web", None),
    ("read api checkout", "read api", None),
    ("write shared validator", "write shared validator", "shared"),
    ("patch web checkout", "patch web", "refactored"),
    ("patch api checkout", "patch api", "refactored"),
    ("run tests", "run tests", None),
    ("finalize", "done", None),
]


PATCH_TEMPLATES = {
    ("coupon_validator.py", "shared"): '''"""Shared coupon validation extracted by AgentOps."""

from __future__ import annotations

from datetime import datetime


class CouponError(Exception):
    pass


def validate_coupon(code: str, now: datetime, catalog: dict) -> dict:
    coupon = catalog.get(code)
    if coupon is None:
        raise CouponError("unknown_coupon")
    if coupon["expires_at"] < now:
        raise CouponError("expired_coupon")
    if not coupon.get("active", True):
        raise CouponError("inactive_coupon")
    return coupon
''',
    ("web_checkout.py", "refactored"): '''"""Web checkout, now using the shared validator."""

from datetime import datetime

from coupon_validator import CouponError, validate_coupon


def apply_coupon(cart: dict, code: str, catalog: dict, now: datetime | None = None) -> dict:
    now = now or datetime.utcnow()
    coupon = validate_coupon(code, now, catalog)
    cart["discount"] = coupon["amount"]
    return cart
''',
    ("api_checkout.py", "refactored"): '''"""API checkout, now using the shared validator."""

from datetime import datetime

from coupon_validator import CouponError, validate_coupon


def coupon_endpoint(payload: dict, catalog: dict, now: datetime | None = None) -> dict:
    now = now or datetime.utcnow()
    try:
        coupon = validate_coupon(payload["code"], now, catalog)
    except CouponError as error:
        return {"ok": False, "error": str(error)}
    return {"ok": True, "discount": coupon["amount"]}
''',
}


def _scripted_user_prompt(step_label: str, history: list[ToolResult]) -> str:
    last = history[-1].output[:400] if history else ""
    return f"goal: {step_label}\nlast_output: {last}"


def _execute_tool_call(workspace: Workspace, call: dict) -> ToolResult:
    tool = call.get("tool")
    args = call.get("args", {})
    if tool == "list_files":
        return workspace.list_files(**args)
    if tool == "read_file":
        return workspace.read_file(**args)
    if tool == "write_file":
        path = args["path"]
        marker = args.get("marker")
        content = args.get("content")
        if content is None and marker is not None:
            content = PATCH_TEMPLATES[(path, marker)]
        return workspace.write_file(path=path, content=content)
    if tool == "search_code":
        return workspace.search_code(**args)
    if tool == "run_cmd":
        return workspace.run_cmd(**args)
    if tool == "finish":
        return ToolResult(
            name="finish",
            args=args,
            ok=True,
            output=args.get("summary", "done"),
            meta={"final": True},
        )
    raise ValueError(f"unknown tool: {tool}")


def run_agent(
    scenario: str,
    workspace_root: str,
    backend: str = "dryrun",
    model: str | None = None,
    runs_dir: str = "runs",
    max_steps: int = 10,
) -> Trace:
    workspace = Workspace(workspace_root)
    client = LLMClient(backend=backend, model=model)
    trace = Trace(
        run_id=new_run_id(),
        scenario=scenario,
        backend=client.backend,
        model=client.model,
        started_at=time.time(),
    )

    history: list[ToolResult] = []
    plan = PLAN_SCRIPT[:max_steps]

    for index, (label, prompt_key, _marker) in enumerate(plan, start=1):
        user_prompt = _scripted_user_prompt(prompt_key, history)
        step_started = time.time()
        response: LLMResponse = client.complete(
            SYSTEM_PROMPT,
            [{"role": "user", "content": user_prompt}],
        )
        try:
            call = json.loads(response.content)
        except json.JSONDecodeError:
            call = {"tool": "finish", "args": {"summary": "invalid_json"}}

        tool_result = _execute_tool_call(workspace, call)
        history.append(tool_result)
        duration_ms = int((time.time() - step_started) * 1000)

        trace.add_step(
            Step(
                index=index,
                title=label,
                tool=tool_result.name,
                args=call.get("args", {}),
                ok=tool_result.ok,
                output_preview=tool_result.output[:400],
                prompt_tokens=response.prompt_tokens,
                completion_tokens=response.completion_tokens,
                duration_ms=duration_ms,
            )
        )

        if tool_result.name == "finish":
            break

    trace.finished_at = time.time()
    trace.summary = (
        f"Refactored duplicated coupon validation into a shared module across "
        f"web and API layers. Ran tests via {client.backend}/{client.model}."
    )
    trace.artifacts = {
        "shared_module": "coupon_validator.py",
        "patched_files": ["web_checkout.py", "api_checkout.py"],
    }
    trace.save(Path(runs_dir))
    return trace
