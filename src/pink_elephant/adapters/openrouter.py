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

from ..budget import BudgetError, BudgetLedger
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
        budget_ledger: str | Path | None = None,
        approved_budget_usd: float | None = None,
        reasoning_effort: str | None = None,
        max_price: dict[str, float] | None = None,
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
        if reasoning_effort not in (None, "none", "minimal", "low", "medium", "high"):
            raise ValueError("unsupported reasoning effort")
        self.reasoning_effort = reasoning_effort
        default_prices = {"prompt": 2.0, "completion": 10.0, "request": 0.0}
        if max_price is not None and (
            set(max_price) != set(default_prices)
            or any(not _finite_number(v) or v < 0 or v > default_prices[k]
                   for k, v in max_price.items())
            or max_price["prompt"] == 0 or max_price["completion"] == 0
        ):
            raise ValueError("custom price caps must be positive token caps no higher than defaults")
        self.configured_price_ceiling = dict(max_price or default_prices)
        if budget_ledger is not None and approved_budget_usd is None:
            raise ValueError("local budget ledger requires an approved total cap")
        self.ledger = BudgetLedger(budget_ledger, approved_budget_usd) if budget_ledger else None
        self.local_budget_metadata = None

    def check_local_budget(self) -> dict[str, Any]:
        """Reserve a doubled full-context charge at request-enforced price caps.

        Text only, no tools/plugins, no retries. Model catalog context size is
        checked live; reported BYOK upstream cost is conservatively added to cost.
        This bounds this harness, not unrelated activity on the same API key.
        """
        if not self.ledger or not self.provider:
            raise AdapterError("local budget mode requires a shared ledger and pinned provider")
        self._headers()  # Check credentials without exposing them.
        request = urllib.request.Request(f"{self.base_url.rstrip('/')}/models", method="GET")
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                models = json.loads(response.read().decode("utf-8"))["data"]
            model = next(m for m in models if m.get("id") == self.model)
            context = model["context_length"]
            if type(context) is not int or not 0 < context <= 2_000_000:
                raise ValueError("unsupported context window")
            if self.reasoning_effort is not None and (
                "reasoning" not in model.get("supported_parameters", [])
                or self.reasoning_effort not in (model.get("reasoning") or {}).get("supported_efforts", [])
            ):
                raise ValueError("reasoning setting not verified by catalog")
        except (OSError, ValueError, KeyError, StopIteration, TypeError) as exc:
            raise AdapterError("cannot verify exact model context window for local reservation") from exc
        # These ceilings are also transmitted on every request. No paid request
        # may occur before this preflight. No search/audio/image/tool inputs exist.
        self.price_ceiling = dict(self.configured_price_ceiling)
        self.reservation_usd = 2 * (
            context * self.price_ceiling["prompt"]
            + self.max_output_tokens * self.price_ceiling["completion"]
        ) / 1_000_000
        self.local_budget_metadata = {
            "mode": "local_reservation", "context_window_tokens": context,
            "per_request_reservation_usd": self.reservation_usd,
            "max_price": self.price_ceiling, "ledger": self.ledger.snapshot(),
            "scope": "this shared ledger only; account settings unchanged",
        }
        return self.local_budget_metadata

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
        reservation = None
        if self.ledger:
            if self.local_budget_metadata is None:
                raise AdapterError("local budget preflight required before inference")
            routing["max_price"] = self.price_ceiling
            reservation = self.ledger.reserve(self.reservation_usd, self.model)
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
        if self.reasoning_effort is not None:
            payload["reasoning"] = {"effort": self.reasoning_effort}
        try:
            data = self._post("chat/completions", payload, self._headers())
        except AdapterError as exc:
            if reservation:
                self.ledger.settle(reservation, None)
            # HTTP envelopes can contain account identifiers and request data.
            # Preserve the status, not the provider's unsanitized error body.
            status = re.match(r"HTTP (\d{3})", str(exc))
            message = (f"HTTP {status.group(1)} from OpenRouter; inspect private provider dashboard"
                       if status else "OpenRouter request failed; cost may be unknown")
            raise AdapterError(message) from None
        if data.get("error"):
            if reservation:
                self.ledger.settle(reservation, None)
            # Error metadata may echo request details; do not persist it blindly.
            raise AdapterError("OpenRouter returned an error envelope; inspect provider dashboard")
        choices = data.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            if reservation:
                self.ledger.settle(reservation, None)
            raise AdapterError("OpenRouter response has no choices (cost may be unknown)")
        choice = choices[0]
        message = choice.get("message", {})
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str):
            if reservation:
                self.ledger.settle(reservation, None)
            raise AdapterError("OpenRouter response has no text content (cost may be unknown)")
        usage = data.get("usage", {})
        accounting_error = None
        if reservation:
            debit = None
            if isinstance(usage, dict) and _finite_number(usage.get("cost")) and usage["cost"] >= 0:
                details = usage.get("cost_details") or {}
                upstream = details.get("upstream_inference_cost") if isinstance(details, dict) else None
                # This may double-count upstream fees; conservative accounting is
                # intentional. Missing BYOK upstream cost remains unknown.
                if usage.get("is_byok") is not True or _finite_number(upstream):
                    debit = usage["cost"] + (upstream if _finite_number(upstream) and upstream >= 0 else 0)
            try:
                self.ledger.settle(reservation, debit)
            except BudgetError as exc:
                accounting_error = str(exc)
            if debit is None:
                accounting_error = "missing cost breakdown; local ledger blocks subsequent calls"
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
                "reasoning_effort": self.reasoning_effort,
                "routing": routing,
                "budget_reservation_id": reservation,
                "budget_accounting_error": accounting_error,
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
