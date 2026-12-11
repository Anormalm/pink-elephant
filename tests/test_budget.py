from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from pink_elephant.adapters import AdapterError, AdapterRequest, OpenRouterChatAdapter
from pink_elephant.budget import BudgetError, BudgetLedger
from pink_elephant.cli import main
from tests.test_openrouter import Response


class BudgetTests(unittest.TestCase):
    def test_cli_does_not_silently_ignore_ledger_for_another_provider(self):
        output = io.StringIO()
        with contextlib.redirect_stderr(output):
            status = main(["study-run", "not-read.json", "--adapter", "echo",
                           "--max-calls", "1", "--budget-ledger", "not-created.sqlite"])
        self.assertEqual(status, 2)
        self.assertIn("only by the OpenRouter", output.getvalue())

    def test_shared_cap_atomic_across_threads(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ledger.sqlite"
            BudgetLedger(path, 25)
            def attempt(_):
                try:
                    BudgetLedger(path, 25).reserve(6, "model")
                    return True
                except BudgetError:
                    return False
            with ThreadPoolExecutor(max_workers=8) as pool:
                self.assertEqual(sum(pool.map(attempt, range(8))), 4)
            with self.assertRaises(BudgetError):
                BudgetLedger(path, 26)

    def test_known_cost_releases_reservation_and_cannot_settle_twice(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = BudgetLedger(Path(tmp) / "ledger", 25)
            token = ledger.reserve(20, "m")
            ledger.settle(token, 1)
            self.assertEqual(ledger.snapshot()["charges"]["settled"]["debit_usd"], 1)
            with self.assertRaises(BudgetError):
                ledger.settle(token, 0)
            ledger.reserve(24, "other-model")

    def test_explicit_unknown_reconciliation_never_refunds_reservation(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = BudgetLedger(Path(tmp) / "ledger", 25)
            token = ledger.reserve(4, "unavailable-route")
            ledger.settle(token, None)
            ledger.charge_unknown_at_ceiling(token)
            self.assertEqual(ledger.snapshot()["charges"]["charged_ceiling"]["debit_usd"], 4)
            ledger.reserve(21, "accessible-route")
            with self.assertRaises(BudgetError):
                ledger.reserve(0.01, "accessible-route")

    def test_unknown_and_excess_cost_stop_future_calls(self):
        for cost in (None, float("nan"), -1, True, 4):
            with self.subTest(cost=cost), tempfile.TemporaryDirectory() as tmp:
                ledger = BudgetLedger(Path(tmp) / "ledger", 25)
                token = ledger.reserve(3, "m")
                if cost == 4:
                    with self.assertRaises(BudgetError):
                        ledger.settle(token, cost)
                else:
                    ledger.settle(token, cost)
                with self.assertRaises(BudgetError):
                    ledger.reserve(1, "m")

    def test_local_preflight_and_price_ceiling_in_request(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            adapter = OpenRouterChatAdapter(
                "vendor/model", api_key="secret", provider="vendor",
                budget_ledger=root / "ledger", approved_budget_usd=25,
            )
            request = AdapterRequest("sys", "task", (), root, root, "id", "stage", 1)
            with self.assertRaises(AdapterError):
                adapter.run(request)
            with patch("urllib.request.urlopen", return_value=Response({
                "data": [{"id": "vendor/model", "context_length": 1_000_000}],
            })):
                metadata = adapter.check_local_budget()
            self.assertGreater(metadata["per_request_reservation_usd"], 4)
            with patch("urllib.request.urlopen", return_value=Response({
                "choices": [{"message": {"content": "response"}}],
                "usage": {"cost": 0.01, "is_byok": True, "cost_details": {"upstream_inference_cost": 0.1}},
            })) as call:
                result = adapter.run(request)
            payload = json.loads(call.call_args.args[0].data)
            self.assertEqual(payload["provider"]["max_price"], {"prompt": 2, "completion": 10, "request": 0})
            self.assertIsNone(result.metadata["budget_accounting_error"])
            self.assertAlmostEqual(adapter.ledger.snapshot()["charges"]["settled"]["debit_usd"], 0.11)

    def test_missing_byok_cost_preserves_response_but_blocks_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            adapter = OpenRouterChatAdapter("vendor/model", api_key="secret", provider="vendor",
                                          budget_ledger=root / "ledger", approved_budget_usd=25)
            with patch("urllib.request.urlopen", return_value=Response({"data": [{"id": "vendor/model", "context_length": 10000}]})):
                adapter.check_local_budget()
            with patch("urllib.request.urlopen", return_value=Response({
                "choices": [{"message": {"content": "preserve me"}}], "usage": {"cost": 0.01, "is_byok": True},
            })):
                result = adapter.run(AdapterRequest("s", "p", (), root, root, "id", "stage", 1))
            self.assertEqual(result.text, "preserve me")
            self.assertTrue(result.metadata["budget_accounting_error"])
            with self.assertRaises(BudgetError):
                adapter.ledger.reserve(1, "m")
