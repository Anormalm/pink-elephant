from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pink_elephant.adapters.base import AdapterError, AdapterRequest, Message
from pink_elephant.adapters.http import AnthropicMessagesAdapter, OpenAIResponsesAdapter


class FakeHTTPResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


def request(root: Path) -> AdapterRequest:
    return AdapterRequest(
        system="system",
        prompt="current",
        history=(Message("user", "before"), Message("assistant", "after")),
        workspace=root,
        runtime_dir=root / "runtime",
        episode_id="episode",
        stage="stage",
        turn_index=0,
    )


class HTTPAdapterTests(unittest.TestCase):
    def test_openai_responses_payload_and_output(self):
        payload = {
            "id": "resp_1",
            "status": "completed",
            "output": [
                {
                    "type": "message",
                    "content": [{"type": "output_text", "text": "result"}],
                }
            ],
            "usage": {"total_tokens": 4},
        }
        with (
            tempfile.TemporaryDirectory() as temporary,
            patch("urllib.request.urlopen", return_value=FakeHTTPResponse(payload)) as urlopen,
        ):
            result = OpenAIResponsesAdapter("model", api_key="key").run(request(Path(temporary)))
            sent = json.loads(urlopen.call_args.args[0].data)
            self.assertFalse(sent["store"])
            self.assertEqual(
                [item["role"] for item in sent["input"]], ["user", "assistant", "user"]
            )
            self.assertEqual(result.text, "result")
            self.assertEqual(result.provider_request_id, "resp_1")

    def test_anthropic_messages_payload_and_output(self):
        payload = {
            "id": "msg_1",
            "content": [{"type": "text", "text": "result"}],
            "usage": {"input_tokens": 3},
        }
        with (
            tempfile.TemporaryDirectory() as temporary,
            patch("urllib.request.urlopen", return_value=FakeHTTPResponse(payload)) as urlopen,
        ):
            result = AnthropicMessagesAdapter("model", api_key="key").run(request(Path(temporary)))
            sent_request = urlopen.call_args.args[0]
            sent = json.loads(sent_request.data)
            self.assertEqual(sent["system"], "system")
            self.assertEqual(sent_request.headers["Anthropic-version"], "2023-06-01")
            self.assertEqual(result.text, "result")

    def test_missing_api_key_fails_before_network(self):
        with (
            tempfile.TemporaryDirectory() as temporary,
            patch.dict("os.environ", {}, clear=True),
            self.assertRaisesRegex(AdapterError, "OPENAI_API_KEY"),
        ):
            OpenAIResponsesAdapter("model").run(request(Path(temporary)))


if __name__ == "__main__":
    unittest.main()
