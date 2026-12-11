"""OpenRouter text completions with explicit routing and credit-limit preflight.

No automatic retries: an ambiguous transport failure may already have incurred cost.
Credit limits are enforced by OpenRouter, not inferred from token-price estimates.
"""

from __future__ import annotations

import json
import math
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .base import AdapterError, AdapterRequest, AdapterResult
from .http import _JSONHTTPAdapter


class OpenRouterChatAdapter(_JSONHTTPAdapter):
    name = "openrouter"

    def __init__(
        self,
        model: str,
        *,
        api_key: str | None = None,
        api_key_file: str | Path | None = None,
        base_url: str = "https://openrouter.ai/api/v1",
        timeout: float = 120.0,
        max_output_tokens: int = 1024,
        temperature: float = 0.2,
        provider: str | None = None,
    ) -> None:
        if not model or "/" not in model or model.startswith("openrouter/"):
            raise ValueError("use an explicit author/model id, not an automatic model router")
        if not math.isfinite(temperature) or not 0 <= temperature <= 2:
            raise ValueError("temperature must be finite and between 0 and 2")
        if (
            type(max_output_tokens) is not int or max_output_tokens < 1
            or not math.isfinite(timeout) or timeout <= 0
        ):
            raise ValueError("output token limit and timeout must be positive")
        if api_key is not None and api_key_file is not None:
            raise ValueError("provide api_key or api_key_file, not both")
        credential = read_key_file(api_key_file) if api_key_file else api_key or os.environ.get("OPENROUTER_API_KEY")
        super().__init__(
            model, credential, base_url,
            timeout, max_output_tokens,
        )
        self.temperature = temperature
        self.provider = provider

    def _headers(self) -> dict[str, str]:
        if not self.api_key:
            raise AdapterError("OPENROUTER_API_KEY is required; do not put it in scenario files")
        return {"authorization": f"Bearer {self.api_key}"}

    def check_credit_limit(self, approved_usd: float) -> dict[str, Any]:
        """Require a lifetime key cap within the approved total, without changing it.

        The key must not be shared or have its cap changed during the study. This
        check intentionally rejects resettable, unlimited, or ambiguous limits.
        """
        if not math.isfinite(approved_usd) or approved_usd <= 0:
            raise ValueError("approved budget must be finite and positive")
        request = urllib.request.Request(
            f"{self.base_url.rstrip('/')}/key", headers=self._headers(), method="GET"
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                envelope = json.loads(response.read().decode("utf-8"))
        except (OSError, ValueError) as exc:
            raise AdapterError("could not verify OpenRouter key budget; no inference sent") from exc
        data = envelope.get("data", {}) if isinstance(envelope, dict) else {}
        if not isinstance(data, dict):
            raise AdapterError("malformed OpenRouter key metadata")
        limit, remaining = data.get("limit"), data.get("limit_remaining")
        if not _finite_number(limit) or not 0 < limit <= approved_usd:
            raise AdapterError(
                "set a dedicated OpenRouter key's lifetime credit limit to the approved "
                "budget or less before running (unlimited keys are rejected)"
            )
        if "limit_reset" not in data or data["limit_reset"] is not None:
            raise AdapterError("OpenRouter key must have a non-resetting lifetime limit")
        if data.get("include_byok_in_limit") is not True:
            raise AdapterError("enable include_byok_in_limit so BYOK routing cannot bypass the cap")
        if not _finite_number(remaining) or not 0 < remaining <= limit:
            raise AdapterError("OpenRouter key has no usable verified remaining credit")
        if data.get("is_management_key") or data.get("is_provisioning_key"):
            raise AdapterError("use a dedicated inference key, not a management key")
        # Do not log labels, key hashes, account identities, or unrelated budgets.
        return {
            "limit_usd": limit, "remaining_usd": remaining, "limit_reset": None,
            "include_byok_in_limit": True,
        }

    def run(self, request: AdapterRequest) -> AdapterResult:
        routing: dict[str, Any] = {"allow_fallbacks": False, "require_parameters": True}
        if self.provider:
            routing["only"] = [self.provider]
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": request.system},
                *({"role": item.role, "content": item.content} for item in request.history),
                {"role": "user", "content": request.prompt},
            ],
            "max_tokens": self.max_output_tokens,
            "temperature": self.temperature,
            "stream": False,
            "provider": routing,
        }
        try:
            data = self._post("chat/completions", payload, self._headers())
        except AdapterError as exc:
            message = str(exc).replace(self.api_key, "[REDACTED]") if self.api_key else str(exc)
            raise AdapterError(message) from None
        if data.get("error"):
            # Error metadata may echo request details; do not persist it blindly.
            raise AdapterError("OpenRouter returned an error envelope; inspect provider dashboard")
        choices = data.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise AdapterError("OpenRouter response has no choices (cost may be unknown)")
        choice = choices[0]
        message = choice.get("message", {})
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str):
            raise AdapterError("OpenRouter response has no text content (cost may be unknown)")
        usage = data.get("usage", {})
        return AdapterResult(
            text=content,
            provider_request_id=data.get("id") if isinstance(data.get("id"), str) else None,
            usage=usage if isinstance(usage, dict) else {},
            metadata={
                "requested_model": self.model,
                "resolved_model": data.get("model"),
                "provider": data.get("provider"),
                "system_fingerprint": data.get("system_fingerprint"),
                "finish_reason": choice.get("finish_reason"),
                "temperature": self.temperature,
                "max_output_tokens": self.max_output_tokens,
                "routing": routing,
            },
        )


def _finite_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def read_key_file(path: str | Path) -> str:
    """Read an explicitly supplied local credential without exposing it in errors."""
    try:
        content = Path(path).expanduser().read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise AdapterError("could not read the explicitly supplied OpenRouter key file") from exc
    matches = re.findall(r"\bsk-or-v1-[a-fA-F0-9]{64}\b", content)
    if len(matches) != 1:
        raise AdapterError("OpenRouter key file must contain exactly one recognized API key")
    return matches[0]
