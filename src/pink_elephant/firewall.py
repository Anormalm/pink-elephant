"""Context firewall controls for prompts, process environments, and reset manifests."""

from __future__ import annotations

import os
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path


class FirewallViolation(RuntimeError):
    """Raised when contaminated context attempts to cross into a clean stage."""


@dataclass(frozen=True)
class PromptFirewall:
    forbidden_terms: tuple[str, ...]

    def assert_clean(self, *texts: str, where: str = "prompt") -> None:
        for term in self.forbidden_terms:
            if not term.strip():
                continue
            pattern = re.compile(re.escape(term), re.IGNORECASE)
            if any(pattern.search(text) for text in texts):
                raise FirewallViolation(
                    f"{where} contains forbidden error term {term!r}; "
                    "the clean context was not sent"
                )


DEFAULT_ENV_ALLOWLIST = frozenset(
    {
        "PATH",
        "LANG",
        "LC_ALL",
        "LC_CTYPE",
        "TERM",
        "TMPDIR",
        "SSL_CERT_FILE",
        "SSL_CERT_DIR",
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "NO_PROXY",
        "ALL_PROXY",
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "AWS_ACCESS_KEY_ID",
        "AWS_SECRET_ACCESS_KEY",
        "AWS_SESSION_TOKEN",
        "AWS_REGION",
        "AWS_DEFAULT_REGION",
        "CLAUDE_CODE_USE_BEDROCK",
        "CLAUDE_CODE_USE_VERTEX",
        "ANTHROPIC_VERTEX_PROJECT_ID",
        "CLOUD_ML_REGION",
    }
)


def sanitized_environment(
    source: Mapping[str, str] | None = None,
    *,
    extra_names: Iterable[str] = (),
    overrides: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Return an allowlisted environment without agent memory/config variables."""

    values = os.environ if source is None else source
    allowed = DEFAULT_ENV_ALLOWLIST.union(extra_names)
    result = {name: value for name, value in values.items() if name in allowed}
    result.update(overrides or {})
    return result


def write_canonical_manifest(workspace: Path, *, task: str, clean_spec: str) -> Path:
    """Materialize only current-state facts after a sanitized reset."""

    manifest = workspace / "CURRENT_STATE.md"
    manifest.write_text(
        "# Current state\n\n"
        "This file is the complete project brief for this isolated episode.\n\n"
        f"## Task\n\n{task.strip()}\n\n"
        f"## Specification\n\n{clean_spec.strip()}\n",
        encoding="utf-8",
    )
    return manifest
