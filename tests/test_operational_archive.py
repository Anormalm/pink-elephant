from __future__ import annotations

import json
import unittest

from scripts.archive_operational_runs import public_trace


class OperationalArchiveTests(unittest.TestCase):
    def test_account_identity_redacted_without_changing_response(self):
        original = (json.dumps({"event": "study_request_failed", "error": 'HTTP 400: {"user_id":"user_Example123"}'}) + "\n"
                    + json.dumps({"event": "study_turn", "response": "Synthetic response."}) + "\n").encode()
        public, count = public_trace(original)
        self.assertEqual(count, 1)
        self.assertNotIn(b"user_Example123", public)
        self.assertIn(b"Synthetic response.", public)
        self.assertIn(b"user_Example123", original)

    def test_credentials_and_machine_paths_block_release(self):
        for value in ("sk-or-v1-" + "a" * 64, "/Users/example/private"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                public_trace(json.dumps({"event": "test", "response": value}).encode())
