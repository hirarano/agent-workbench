"""Tests for the workspace tool layer."""

from __future__ import annotations

from pathlib import Path

import pytest

from agentops.tools import Workspace


def _make_workspace(tmp_path: Path) -> Workspace:
    (tmp_path / "a.py").write_text("def foo():\n    return 1\n", encoding="utf-8")
    (tmp_path / "b.py").write_text("def foo():\n    return 2\n", encoding="utf-8")
    return Workspace(str(tmp_path))


def test_list_files_returns_relative_paths(tmp_path):
    ws = _make_workspace(tmp_path)
    result = ws.list_files("**/*.py")
    assert result.ok
    assert sorted(result.output.splitlines()) == ["a.py", "b.py"]
    assert result.meta["count"] == 2


def test_search_code_finds_matches(tmp_path):
    ws = _make_workspace(tmp_path)
    result = ws.search_code(r"def foo")
    assert result.meta["matches"] == 2


def test_write_file_creates_nested_path(tmp_path):
    ws = _make_workspace(tmp_path)
    result = ws.write_file("nested/dir/c.py", "x = 1\n")
    assert result.ok
    assert (tmp_path / "nested/dir/c.py").read_text(encoding="utf-8") == "x = 1\n"


def test_workspace_blocks_path_escape(tmp_path):
    ws = _make_workspace(tmp_path)
    with pytest.raises(PermissionError):
        ws.read_file("../escape.txt")
