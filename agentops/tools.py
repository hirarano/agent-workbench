"""Filesystem and shell tools the agent can call.

Every tool returns a structured dict so the trace can be replayed and rendered
in the dashboard. Tools refuse to operate outside the configured workspace
root to keep agent runs contained.
"""

from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ToolResult:
    name: str
    args: dict
    ok: bool
    output: str
    meta: dict


class Workspace:
    def __init__(self, root: str):
        self.root = Path(root).resolve()
        if not self.root.exists():
            raise FileNotFoundError(f"workspace root not found: {self.root}")

    def _resolve(self, relative: str) -> Path:
        candidate = (self.root / relative).resolve()
        if self.root not in candidate.parents and candidate != self.root:
            raise PermissionError(f"path escapes workspace: {relative}")
        return candidate

    # --- tools -----------------------------------------------------------------

    def list_files(self, glob: str = "**/*") -> ToolResult:
        files = sorted(
            str(p.relative_to(self.root))
            for p in self.root.glob(glob)
            if p.is_file() and "__pycache__" not in p.parts
        )
        return ToolResult(
            name="list_files",
            args={"glob": glob},
            ok=True,
            output="\n".join(files),
            meta={"count": len(files)},
        )

    def read_file(self, path: str) -> ToolResult:
        target = self._resolve(path)
        text = target.read_text(encoding="utf-8")
        return ToolResult(
            name="read_file",
            args={"path": path},
            ok=True,
            output=text,
            meta={"bytes": len(text), "lines": text.count("\n") + 1},
        )

    def write_file(self, path: str, content: str) -> ToolResult:
        target = self._resolve(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return ToolResult(
            name="write_file",
            args={"path": path, "bytes": len(content)},
            ok=True,
            output=f"wrote {len(content)} bytes to {path}",
            meta={"bytes": len(content)},
        )

    def search_code(self, pattern: str, glob: str = "**/*.py") -> ToolResult:
        regex = re.compile(pattern)
        hits: list[str] = []
        for path in self.root.glob(glob):
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            try:
                lines = path.read_text(encoding="utf-8").splitlines()
            except UnicodeDecodeError:
                continue
            for line_no, line in enumerate(lines, start=1):
                if regex.search(line):
                    rel = path.relative_to(self.root)
                    hits.append(f"{rel}:{line_no}: {line.strip()}")
        return ToolResult(
            name="search_code",
            args={"pattern": pattern, "glob": glob},
            ok=True,
            output="\n".join(hits),
            meta={"matches": len(hits)},
        )

    def run_cmd(self, cmd: list[str], timeout: int = 30) -> ToolResult:
        completed = subprocess.run(
            cmd,
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=timeout,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        )
        output = completed.stdout + completed.stderr
        return ToolResult(
            name="run_cmd",
            args={"cmd": cmd},
            ok=completed.returncode == 0,
            output=output,
            meta={"returncode": completed.returncode},
        )
