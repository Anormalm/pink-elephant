"""Stable adapter contract shared by APIs, CLIs, and test doubles."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol


class AdapterError(RuntimeError):
    """Raised when a provider or coding-agent process fails."""


@dataclass(frozen=True)
class Message:
    role: str
    content: str

    def __post_init__(self) -> None:
        if self.role not in {"user", "assistant"}:
            raise ValueError(f"unsupported message role: {self.role!r}")


@dataclass(frozen=True)
class AdapterRequest:
    system: str
    prompt: str
    history: tuple[Message, ...]
    workspace: Path
    runtime_dir: Path
    episode_id: str
    stage: str
    turn_index: int


@dataclass(frozen=True)
class AdapterResult:
    text: str
    provider_request_id: str | None = None
    usage: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)


class Adapter(Protocol):
    name: str
    model: str | None
    manages_workspace: bool

    def run(self, request: AdapterRequest) -> AdapterResult:
        """Execute exactly one controlled benchmark turn."""
