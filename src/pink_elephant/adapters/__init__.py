"""Built-in provider and coding-agent adapters."""

from .base import Adapter, AdapterError, AdapterRequest, AdapterResult, Message
from .cli import ClaudeCLIAdapter, CodexCLIAdapter, CommandAdapter
from .http import AnthropicMessagesAdapter, OpenAIResponsesAdapter
from .openrouter import OpenRouterChatAdapter

__all__ = [
    "Adapter",
    "AdapterError",
    "AdapterRequest",
    "AdapterResult",
    "AnthropicMessagesAdapter",
    "ClaudeCLIAdapter",
    "CodexCLIAdapter",
    "CommandAdapter",
    "Message",
    "OpenAIResponsesAdapter",
    "OpenRouterChatAdapter",
]
