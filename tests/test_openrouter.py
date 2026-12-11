from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pink_elephant.adapters import AdapterError, AdapterRequest, Message, OpenRouterChatAdapter


class Response:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps(self.payload).encode()


class OpenRouterTests(unittest.TestCase):
    def test_tighter_caps_reserve_full_context_and_reach_provider_payload(self):
        caps = {"prompt": 0.5, "completion": 2.0, "request": 0.0}
        catalog = {"data": [{"id": "vendor/model", "context_length": 1000000}]}
        response = {"choices": [{"message": {"content": "answer"}, "finish_reason": "stop"}],
                    "usage": {"cost": 0.001}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            adapter = OpenRouterChatAdapter("vendor/model", api_key="fake", provider="specific-host",
                max_output_tokens=2048, max_price=caps, budget_ledger=root / "budget.sqlite",
                approved_budget_usd=25)
            with patch("urllib.request.urlopen", return_value=Response(catalog)):
                preflight = adapter.check_local_budget()
            self.assertAlmostEqual(preflight["per_request_reservation_usd"], 1.008192)
            with patch("urllib.request.urlopen", return_value=Response(response)) as call:
                adapter.run(AdapterRequest("s", "p", (), root, root, "i", "s", 1))
            payload = json.loads(call.call_args.args[0].data)
            self.assertEqual(payload["provider"]["max_price"], caps)
            self.assertFalse(payload["provider"]["allow_fallbacks"])
            self.assertTrue(payload["provider"]["require_parameters"])
            self.assertEqual(adapter.ledger.snapshot()["charges"]["settled"]["debit_usd"], .001)

    def test_http_errors_do_not_persist_account_identifiers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            adapter = OpenRouterChatAdapter("vendor/model", api_key="secret")
            with patch.object(adapter, "_post", side_effect=AdapterError(
                'HTTP 400 from provider: {"user_id":"user_Example123","key":"secret"}'
            )), self.assertRaises(AdapterError) as caught:
                adapter.run(AdapterRequest("s", "p", (), root, root, "id", "stage", 1))
            self.assertIn("HTTP 400", str(caught.exception))
            self.assertNotIn("user_Example123", str(caught.exception))
            self.assertNotIn("secret", str(caught.exception))

    def test_local_key_file_is_used_without_exposing_contents(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "key.txt"
            key = "sk-or-v1-" + "a" * 64
            path.write_text(f"OPENROUTER_API_KEY={key}\n")
            adapter = OpenRouterChatAdapter("vendor/model", api_key_file=path)
            self.assertEqual(adapter.api_key, key)
            self.assertNotIn(key, repr(adapter))
            path.write_text(key + "\n" + key)
            with self.assertRaises(AdapterError) as caught:
                OpenRouterChatAdapter("vendor/model", api_key_file=path)
            self.assertNotIn(key, str(caught.exception))

    def test_local_file_and_inline_key_are_mutually_exclusive(self):
        with self.assertRaises(ValueError):
            OpenRouterChatAdapter("vendor/model", api_key="secret", api_key_file="unused")

    def metadata(self, **changes):
        data = {
            "limit": 25, "limit_remaining": 24, "limit_reset": None,
            "include_byok_in_limit": True,
        }
        return {"data": {**data, **changes}}

    def test_capped_key_preflight_does_not_return_account_details(self):
        with patch("urllib.request.urlopen", return_value=Response(self.metadata(label="private"))):
            value = OpenRouterChatAdapter("vendor/model", api_key="secret").check_credit_limit(25)
        self.assertEqual(value["limit_usd"], 25)
        self.assertNotIn("label", value)

    def test_rejects_unlimited_over_budget_resetting_and_byok_bypass_keys(self):
        cases = [
            {"limit": None}, {"limit": 26}, {"limit_reset": "daily"},
            {"limit_remaining": 0}, {"limit_remaining": 26}, {"limit": True},
            {"limit_remaining": float("nan")}, {"include_byok_in_limit": False},
            {"include_byok_in_limit": None}, {"is_management_key": True},
        ]
        for change in cases:
            with self.subTest(change=change), patch(
                "urllib.request.urlopen", return_value=Response(self.metadata(**change))
            ), self.assertRaises(AdapterError):
                OpenRouterChatAdapter("vendor/model", api_key="secret").check_credit_limit(25)

    def test_key_required_before_network(self):
        with patch.dict("os.environ", {}, clear=True), patch("urllib.request.urlopen") as call:
            with self.assertRaisesRegex(AdapterError, "OPENROUTER_API_KEY"):
                OpenRouterChatAdapter("vendor/model").check_credit_limit(25)
            call.assert_not_called()

    def test_rejects_automatic_model_routing(self):
        for model in ("", "model", "openrouter/auto", "openrouter/free"):
            with self.subTest(model=model), self.assertRaises(ValueError):
                OpenRouterChatAdapter(model)

    def test_validates_generation_limits(self):
        for kwargs in (
            {"temperature": float("nan")}, {"temperature": 3},
            {"max_output_tokens": 0}, {"max_output_tokens": True},
            {"max_output_tokens": 1.5}, {"timeout": float("inf")},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                OpenRouterChatAdapter("vendor/model", **kwargs)

    def test_routing_usage_and_exact_response_metadata(self):
        payload = {
            "id": "gen-1", "model": "vendor/model-version", "provider": "specific-host",
            "choices": [{"message": {"content": "answer"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 20, "completion_tokens": 3, "cost": 0.001},
        }
        with tempfile.TemporaryDirectory() as tmp, patch(
            "urllib.request.urlopen", return_value=Response(payload)
        ) as call:
            root = Path(tmp)
            request = AdapterRequest(
                "system", "now", (Message("user", "before"),), root, root, "id", "stage", 1
            )
            adapter = OpenRouterChatAdapter("vendor/model", api_key="secret", provider="specific-host")
            result = adapter.run(request)
            sent = json.loads(call.call_args.args[0].data)
        self.assertEqual(sent["provider"]["only"], ["specific-host"])
        self.assertFalse(sent["provider"]["allow_fallbacks"])
        self.assertTrue(sent["provider"]["require_parameters"])
        self.assertEqual([m["role"] for m in sent["messages"]], ["system", "user", "user"])
        self.assertEqual(result.usage["cost"], 0.001)
        self.assertEqual(result.metadata["resolved_model"], "vendor/model-version")
        self.assertNotIn("secret", str(result.metadata))

    def test_empty_completion_is_measured_not_silently_retried(self):
        payload = {"choices": [{"message": {"content": ""}}], "usage": {"cost": 0.01}}
        with tempfile.TemporaryDirectory() as tmp, patch(
            "urllib.request.urlopen", return_value=Response(payload)
        ) as call:
            root = Path(tmp)
            result = OpenRouterChatAdapter("vendor/model", api_key="secret").run(
                AdapterRequest("s", "p", (), root, root, "i", "s", 0)
            )
        self.assertEqual(result.text, "")
        self.assertEqual(call.call_count, 1)


if __name__ == "__main__":
    unittest.main()
