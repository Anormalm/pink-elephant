"""Isolated coding-agent and generic command adapters."""

from __future__ import annotations

import json
import shlex
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from ..firewall import sanitized_environment
from .base import AdapterError, AdapterRequest, AdapterResult


def render_transcript(request: AdapterRequest, *, include_system: bool = True) -> str:
    sections = [f"<system>\n{request.system}\n</system>"] if include_system else []
    for message in request.history:
        sections.append(f"<{message.role}>\n{message.content}\n</{message.role}>")
    sections.append(f"<user>\n{request.prompt}\n</user>")
    return "\n\n".join(sections)


@dataclass
class CommandAdapter:
    """Run any argv template without a shell.

    Supported placeholders are ``{workspace}``, ``{prompt}``, and ``{model}``.
    If ``{prompt}`` is absent, the controlled transcript is passed on stdin.
    """

    command: Sequence[str] | str
    model: str | None = None
    timeout: float = 300.0
    manages_workspace: bool = True
    name: str = "command"

    def run(self, request: AdapterRequest) -> AdapterResult:
        template = (
            shlex.split(self.command) if isinstance(self.command, str) else list(self.command)
        )
        if not template:
            raise AdapterError("command adapter received an empty command")
        transcript = render_transcript(request)
        values = {
            "workspace": str(request.workspace),
            "prompt": transcript,
            "model": self.model or "",
        }
        argv = [part.format_map(values) for part in template]
        send_stdin = not any("{prompt}" in part for part in template)
        completed = _run_process(
            argv,
            request=request,
            timeout=self.timeout,
            input_text=transcript if send_stdin else None,
        )
        return AdapterResult(
            text=completed.stdout.strip(),
            metadata={"returncode": completed.returncode, "stderr": completed.stderr[-4000:]},
        )


@dataclass
class CodexCLIAdapter:
    model: str | None = None
    executable: str = "codex"
    timeout: float = 600.0
    sandbox: str = "workspace-write"
    manages_workspace: bool = True
    name: str = "codex"

    def run(self, request: AdapterRequest) -> AdapterResult:
        request.runtime_dir.mkdir(parents=True, exist_ok=True)
        last_message = request.runtime_dir / f"codex-{request.turn_index:03d}.txt"
        argv = [
            self.executable,
            "exec",
            "--ephemeral",
            "--ignore-user-config",
            "--ignore-rules",
            "--skip-git-repo-check",
            "--sandbox",
            self.sandbox,
            "--color",
            "never",
            "--json",
            "--output-last-message",
            str(last_message),
            "-C",
            str(request.workspace),
        ]
        if self.model:
            argv.extend(["--model", self.model])
        argv.append("-")
        completed = _run_process(
            argv,
            request=request,
            timeout=self.timeout,
            input_text=render_transcript(request),
        )
        text = last_message.read_text(encoding="utf-8").strip() if last_message.exists() else ""
        if not text:
            text = _codex_last_message(completed.stdout)
        if not text:
            raise AdapterError("Codex completed without a final assistant message")
        event_types: dict[str, int] = {}
        for line in completed.stdout.splitlines():
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            event_type = str(event.get("type", "unknown"))
            event_types[event_type] = event_types.get(event_type, 0) + 1
        return AdapterResult(
            text=text,
            metadata={
                "returncode": completed.returncode,
                "event_types": event_types,
                "stderr": completed.stderr[-4000:],
            },
        )


@dataclass
class ClaudeCLIAdapter:
    model: str | None = None
    executable: str = "claude"
    timeout: float = 600.0
    max_budget_usd: float | None = None
    manages_workspace: bool = True
    name: str = "claude"

    def run(self, request: AdapterRequest) -> AdapterResult:
        argv = [
            self.executable,
            "--print",
            "--bare",
            "--safe-mode",
            "--disable-slash-commands",
            "--no-chrome",
            "--no-session-persistence",
            "--strict-mcp-config",
            "--mcp-config",
            '{"mcpServers":{}}',
            "--permission-mode",
            "acceptEdits",
            "--tools",
            "Read,Write,Edit,Glob,Grep",
            "--output-format",
            "json",
            "--system-prompt",
            request.system,
        ]
        if self.model:
            argv.extend(["--model", self.model])
        if self.max_budget_usd is not None:
            argv.extend(["--max-budget-usd", str(self.max_budget_usd)])
        argv.append(render_transcript(request, include_system=False))
        completed = _run_process(argv, request=request, timeout=self.timeout)
        try:
            payload = json.loads(completed.stdout)
        except json.JSONDecodeError as exc:
            raise AdapterError("Claude returned invalid JSON output") from exc
        text = str(payload.get("result", "")).strip()
        if not text:
            raise AdapterError("Claude completed without a result")
        usage = payload.get("usage") if isinstance(payload.get("usage"), dict) else {}
        return AdapterResult(
            text=text,
            provider_request_id=_string_or_none(payload.get("session_id")),
            usage=dict(usage),
            metadata={
                "is_error": payload.get("is_error"),
                "duration_ms": payload.get("duration_ms"),
                "total_cost_usd": payload.get("total_cost_usd"),
                "stderr": completed.stderr[-4000:],
            },
        )


def _run_process(
    argv: Sequence[str],
    *,
    request: AdapterRequest,
    timeout: float,
    input_text: str | None = None,
) -> subprocess.CompletedProcess[str]:
    try:
        completed = subprocess.run(
            list(argv),
            cwd=request.workspace,
            env=sanitized_environment(),
            input=input_text,
            text=True,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        raise AdapterError(f"adapter executable not found: {argv[0]}") from exc
    except subprocess.TimeoutExpired as exc:
        raise AdapterError(f"adapter timed out after {timeout:g} seconds") from exc
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout)[-4000:]
        raise AdapterError(f"adapter exited with {completed.returncode}: {detail}")
    return completed


def _codex_last_message(stdout: str) -> str:
    messages: list[str] = []
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        item = event.get("item")
        if isinstance(item, dict) and item.get("type") == "agent_message":
            text = item.get("text")
            if isinstance(text, str):
                messages.append(text)
    return messages[-1] if messages else ""


def _string_or_none(value: Any) -> str | None:
    return value if isinstance(value, str) else None
