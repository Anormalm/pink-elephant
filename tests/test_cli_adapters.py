from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pink_elephant.adapters.base import AdapterRequest
from pink_elephant.adapters.cli import ClaudeCLIAdapter, CodexCLIAdapter, CommandAdapter


def request(root: Path) -> AdapterRequest:
    return AdapterRequest(
        system="controlled system",
        prompt="current prompt",
        history=(),
        workspace=root / "workspace",
        runtime_dir=root / "runtime",
        episode_id="episode",
        stage="stage",
        turn_index=0,
    )


class CLIAdapterTests(unittest.TestCase):
    def test_command_adapter_never_uses_shell(self):
        with tempfile.TemporaryDirectory() as temporary:
            req = request(Path(temporary))
            req.workspace.mkdir()
            completed = subprocess.CompletedProcess(["agent"], 0, "ok\n", "")
            with patch("subprocess.run", return_value=completed) as run:
                result = CommandAdapter("agent --root {workspace}").run(req)
            self.assertEqual(result.text, "ok")
            self.assertNotIn("shell", run.call_args.kwargs)
            self.assertIn("<system>", run.call_args.kwargs["input"])

    def test_codex_uses_ephemeral_ignored_config(self):
        with tempfile.TemporaryDirectory() as temporary:
            req = request(Path(temporary))
            req.workspace.mkdir()
            req.runtime_dir.mkdir()
            (req.runtime_dir / "codex-000.txt").write_text("done", encoding="utf-8")
            completed = subprocess.CompletedProcess(
                ["codex"], 0, '{"type":"turn.completed"}\n', ""
            )
            with patch("subprocess.run", return_value=completed) as run:
                result = CodexCLIAdapter(model="model").run(req)
            argv = run.call_args.args[0]
            self.assertIn("--ephemeral", argv)
            self.assertIn("--ignore-user-config", argv)
            self.assertIn("--ignore-rules", argv)
            self.assertEqual(result.text, "done")

    def test_claude_uses_bare_nonpersistent_mode(self):
        with tempfile.TemporaryDirectory() as temporary:
            req = request(Path(temporary))
            req.workspace.mkdir()
            stdout = json.dumps({"result": "done", "usage": {"input_tokens": 3}})
            completed = subprocess.CompletedProcess(["claude"], 0, stdout, "")
            with patch("subprocess.run", return_value=completed) as run:
                result = ClaudeCLIAdapter(model="model").run(req)
            argv = run.call_args.args[0]
            self.assertIn("--bare", argv)
            self.assertIn("--safe-mode", argv)
            self.assertIn("--no-session-persistence", argv)
            self.assertIn("--strict-mcp-config", argv)
            self.assertEqual(argv.count("controlled system"), 1)
            self.assertEqual(result.text, "done")


if __name__ == "__main__":
    unittest.main()
