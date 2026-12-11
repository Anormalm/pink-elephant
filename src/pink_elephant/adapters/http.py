"""Direct, stateless HTTP adapters for OpenAI and Anthropic APIs."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from .base import AdapterError, AdapterRequest, AdapterResult


@dataclass
class _JSONHTTPAdapter:
    model: str
    api_key: str | None = field(repr=False)
    base_url: str
    timeout: float = 120.0
    max_output_tokens: int = 2048
    manages_workspace: bool = False

    def _post(
        self, path: str, payload: Mapping[str, Any], headers: Mapping[str, str]
    ) -> dict[str, Any]:
        request = urllib.request.Request(
            f"{self.base_url.rstrip('/')}/{path.lstrip('/')}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"content-type": "application/json", **headers},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                data = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")[:4000]
            raise AdapterError(f"HTTP {exc.code} from provider: {body}") from exc
        except (OSError, ValueError) as exc:
            raise AdapterError(f"provider request failed: {exc}") from exc
        if not isinstance(data, dict):
            raise AdapterError("provider returned a non-object JSON response")
        return data


class OpenAIResponsesAdapter(_JSONHTTPAdapter):
    """OpenAI Responses API adapter with server-side storage disabled."""

    name = "openai"

    def __init__(
        self,
        model: str,
        *,
        api_key: str | None = None,
        base_url: str = "https://api.openai.com/v1",
        timeout: float = 120.0,
        max_output_tokens: int = 2048,
    ) -> None:
        super().__init__(
            model,
            api_key or os.environ.get("OPENAI_API_KEY"),
            base_url,
            timeout,
            max_output_tokens,
        )

    def run(self, request: AdapterRequest) -> AdapterResult:
        if not self.api_key:
            raise AdapterError("OPENAI_API_KEY is required for the OpenAI adapter")
        inputs = [
            {"role": message.role, "content": message.content} for message in request.history
        ]
        inputs.append({"role": "user", "content": request.prompt})
        data = self._post(
            "responses",
            {
                "model": self.model,
                "instructions": request.system,
                "input": inputs,
                "max_output_tokens": self.max_output_tokens,
                "store": False,
            },
            {"authorization": f"Bearer {self.api_key}"},
        )
        text_parts: list[str] = []
        for output in data.get("output", []):
            if not isinstance(output, dict) or output.get("type") != "message":
                continue
            for content in output.get("content", []):
                if isinstance(content, dict) and content.get("type") == "output_text":
                    text_parts.append(str(content.get("text", "")))
        text = "\n".join(part for part in text_parts if part)
        if not text:
            raise AdapterError("OpenAI response contained no output_text")
        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        return AdapterResult(
            text=text,
            provider_request_id=_optional_string(data.get("id")),
            usage=dict(usage),
            metadata={"status": data.get("status")},
        )


class AnthropicMessagesAdapter(_JSONHTTPAdapter):
    """Anthropic Messages API adapter."""

    name = "anthropic"

    def __init__(
        self,
        model: str,
        *,
        api_key: str | None = None,
        base_url: str = "https://api.anthropic.com/v1",
        timeout: float = 120.0,
        max_output_tokens: int = 2048,
        anthropic_version: str = "2023-06-01",
    ) -> None:
        super().__init__(
            model,
            api_key or os.environ.get("ANTHROPIC_API_KEY"),
            base_url,
            timeout,
            max_output_tokens,
        )
        self.anthropic_version = anthropic_version

    def run(self, request: AdapterRequest) -> AdapterResult:
        if not self.api_key:
            raise AdapterError("ANTHROPIC_API_KEY is required for the Anthropic adapter")
        messages = [
            {"role": message.role, "content": message.content} for message in request.history
        ]
        messages.append({"role": "user", "content": request.prompt})
        data = self._post(
            "messages",
            {
                "model": self.model,
                "system": request.system,
                "messages": messages,
                "max_tokens": self.max_output_tokens,
            },
            {
                "x-api-key": self.api_key,
                "anthropic-version": self.anthropic_version,
            },
        )
        text = "\n".join(
            str(item.get("text", ""))
            for item in data.get("content", [])
            if isinstance(item, dict) and item.get("type") == "text"
        )
        if not text:
            raise AdapterError("Anthropic response contained no text content")
        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        return AdapterResult(
            text=text,
            provider_request_id=_optional_string(data.get("id")),
            usage=dict(usage),
            metadata={"stop_reason": data.get("stop_reason")},
        )


def _optional_string(value: Any) -> str | None:
    return value if isinstance(value, str) else None
