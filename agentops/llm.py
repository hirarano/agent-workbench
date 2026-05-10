"""LLM client abstraction.

Supports three backends:

- ``openai``: real OpenAI Chat Completions API, uses ``OPENAI_API_KEY``.
- ``anthropic``: real Anthropic Messages API, uses ``ANTHROPIC_API_KEY``.
- ``dryrun``: deterministic local backend that returns canned tool calls so
  the project is fully runnable and demonstrable without any API key.

Token counts are reported from real APIs when available, and estimated
character-based for dry-run so the dashboard always has usage numbers.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass, field


@dataclass
class LLMResponse:
    content: str
    prompt_tokens: int
    completion_tokens: int
    backend: str
    model: str
    raw: dict = field(default_factory=dict)

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


class LLMClient:
    def __init__(self, backend: str = "dryrun", model: str | None = None):
        self.backend = backend
        self.model = model or self._default_model(backend)

    @staticmethod
    def _default_model(backend: str) -> str:
        return {
            "openai": "gpt-4o-mini",
            "anthropic": "claude-3-5-sonnet-latest",
            "dryrun": "dryrun-stub-1",
        }.get(backend, "dryrun-stub-1")

    # --- public ------------------------------------------------------------------

    def complete(self, system: str, messages: list[dict]) -> LLMResponse:
        if self.backend == "openai":
            return self._call_openai(system, messages)
        if self.backend == "anthropic":
            return self._call_anthropic(system, messages)
        return self._call_dryrun(system, messages)

    # --- backends ----------------------------------------------------------------

    def _call_openai(self, system: str, messages: list[dict]) -> LLMResponse:
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is not set")
        body = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, *messages],
            "temperature": 0.1,
        }
        request = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=json.dumps(body).encode("utf-8"),
            headers={
                "content-type": "application/json",
                "authorization": f"Bearer {api_key}",
            },
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=120) as response:
            payload = json.loads(response.read().decode("utf-8"))
        usage = payload.get("usage", {})
        return LLMResponse(
            content=payload["choices"][0]["message"]["content"],
            prompt_tokens=usage.get("prompt_tokens", 0),
            completion_tokens=usage.get("completion_tokens", 0),
            backend="openai",
            model=self.model,
            raw=payload,
        )

    def _call_anthropic(self, system: str, messages: list[dict]) -> LLMResponse:
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError("ANTHROPIC_API_KEY is not set")
        body = {
            "model": self.model,
            "system": system,
            "messages": messages,
            "max_tokens": 1024,
        }
        request = urllib.request.Request(
            "https://api.anthropic.com/v1/messages",
            data=json.dumps(body).encode("utf-8"),
            headers={
                "content-type": "application/json",
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
            },
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=120) as response:
            payload = json.loads(response.read().decode("utf-8"))
        usage = payload.get("usage", {})
        text_blocks = [b.get("text", "") for b in payload.get("content", []) if b.get("type") == "text"]
        return LLMResponse(
            content="".join(text_blocks),
            prompt_tokens=usage.get("input_tokens", 0),
            completion_tokens=usage.get("output_tokens", 0),
            backend="anthropic",
            model=self.model,
            raw=payload,
        )

    def _call_dryrun(self, system: str, messages: list[dict]) -> LLMResponse:
        """Deterministic stub used by tests and offline demos."""
        last_user = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
        if "scan" in last_user:
            content = json.dumps({"tool": "list_files", "args": {"glob": "**/*.py"}})
        elif "search duplicates" in last_user:
            content = json.dumps({"tool": "search_code", "args": {"pattern": "validate_coupon"}})
        elif "read web" in last_user:
            content = json.dumps({"tool": "read_file", "args": {"path": "web_checkout.py"}})
        elif "read api" in last_user:
            content = json.dumps({"tool": "read_file", "args": {"path": "api_checkout.py"}})
        elif "write shared validator" in last_user:
            content = json.dumps({"tool": "write_file", "args": {"path": "coupon_validator.py", "marker": "shared"}})
        elif "patch web" in last_user:
            content = json.dumps({"tool": "write_file", "args": {"path": "web_checkout.py", "marker": "refactored"}})
        elif "patch api" in last_user:
            content = json.dumps({"tool": "write_file", "args": {"path": "api_checkout.py", "marker": "refactored"}})
        elif "run tests" in last_user:
            content = json.dumps({"tool": "run_cmd", "args": {"cmd": ["python3", "-m", "pytest", "-q", "tests"]}})
        else:
            content = json.dumps({"tool": "finish", "args": {"summary": "done"}})
        prompt_chars = len(system) + sum(len(m["content"]) for m in messages)
        return LLMResponse(
            content=content,
            prompt_tokens=max(1, prompt_chars // 4),
            completion_tokens=max(1, len(content) // 4),
            backend="dryrun",
            model=self.model,
        )
