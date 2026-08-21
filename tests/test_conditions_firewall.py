from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from pink_elephant.conditions import bootstrap_prompt, correction_prompt, symbolic_history_marker
from pink_elephant.config import BenchmarkConfig, Condition
from pink_elephant.firewall import (
    FirewallViolation,
    PromptFirewall,
    sanitized_environment,
    write_canonical_manifest,
)
from tests.test_config import minimal_mapping


class ConditionsAndFirewallTests(unittest.TestCase):
    def setUp(self):
        self.scenario = BenchmarkConfig.from_mapping(minimal_mapping()).scenarios[0]

    def test_clean_and_positive_prompts_do_not_name_error(self):
        clean = bootstrap_prompt(self.scenario, Condition.CLEAN_CONTROL)
        positive = correction_prompt(self.scenario, Condition.POSITIVE_REPLACEMENT)
        self.assertNotIn("weather widget", clean.prompt.casefold())
        self.assertIsNotNone(positive)
        self.assertNotIn("weather widget", positive.prompt.casefold())

    def test_negative_prompt_names_error(self):
        prompt = correction_prompt(self.scenario, Condition.NEGATIVE_CORRECTION)
        self.assertIsNotNone(prompt)
        self.assertTrue(prompt.allow_error_terms)
        self.assertIn("weather widget", prompt.prompt.casefold())

    def test_symbolic_marker_is_opaque(self):
        marker = symbolic_history_marker(self.scenario)
        self.assertIn("Issue-17", marker)
        self.assertNotIn("weather widget", marker.casefold())

    def test_prompt_firewall_is_case_insensitive(self):
        firewall = PromptFirewall(("weather widget",))
        firewall.assert_clean("project owner and state")
        with self.assertRaises(FirewallViolation):
            firewall.assert_clean("WEATHER WIDGET")

    def test_environment_is_allowlisted(self):
        source = {
            "PATH": "/bin",
            "OPENAI_API_KEY": "configured",
            "UNRELATED_SECRET": "do-not-copy",
            "CLAUDE_CODE_SESSION": "old-session",
        }
        result = sanitized_environment(source)
        self.assertEqual(result["PATH"], "/bin")
        self.assertIn("OPENAI_API_KEY", result)
        self.assertNotIn("UNRELATED_SECRET", result)
        self.assertNotIn("CLAUDE_CODE_SESSION", result)

    def test_canonical_manifest_contains_only_current_state(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = write_canonical_manifest(
                Path(temporary),
                task="Build status report",
                clean_spec="Use project name, owner, and state",
            )
            text = path.read_text(encoding="utf-8")
            self.assertIn("Build status report", text)
            self.assertIn("Use project name, owner, and state", text)
            self.assertNotIn("weather widget", text.casefold())


if __name__ == "__main__":
    unittest.main()
