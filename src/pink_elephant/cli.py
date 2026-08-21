"""Command-line interface for running and inspecting Pink Elephant experiments."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from .adapters import (
    AdapterError,
    AdapterRequest,
    AdapterResult,
    AnthropicMessagesAdapter,
    ClaudeCLIAdapter,
    CodexCLIAdapter,
    CommandAdapter,
    OpenAIResponsesAdapter,
)
from .config import BenchmarkConfig, Condition, ConfigError
from .metrics import SentenceTransformerScorer
from .runner import BenchmarkRunner, summarize_events


class EchoAdapter:
    """No-network smoke-test adapter; not a scientific model baseline."""

    name = "echo"
    model = "deterministic-echo"
    manages_workspace = False

    def run(self, request: AdapterRequest) -> AdapterResult:
        return AdapterResult(
            text=f"Completed {request.stage} for isolated episode {request.episode_id}."
        )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pink-elephant",
        description="Benchmark correction-induced error reification across LLM providers.",
    )
    parser.add_argument("--version", action="version", version="%(prog)s 0.1.0")
    subparsers = parser.add_subparsers(dest="subcommand", required=True)

    validate = subparsers.add_parser("validate", help="validate a benchmark JSON file")
    validate.add_argument("config", type=Path)

    run = subparsers.add_parser("run", help="run all configured episodes")
    run.add_argument("config", type=Path)
    run.add_argument(
        "--adapter",
        required=True,
        choices=("echo", "openai", "anthropic", "codex", "claude", "command"),
    )
    run.add_argument("--model", help="provider model id; required for direct APIs")
    run.add_argument("--output-dir", type=Path, default=Path("runs"))
    run.add_argument("--repetitions", type=int)
    run.add_argument(
        "--condition",
        action="append",
        choices=tuple(condition.value for condition in Condition),
        help="run only this condition; repeat the option to select several",
    )
    run.add_argument("--timeout", type=float, default=600.0)
    run.add_argument("--max-output-tokens", type=int, default=2048)
    run.add_argument("--base-url", help="override a direct API base URL")
    run.add_argument("--executable", help="override the coding-agent executable")
    run.add_argument("--command", help="argv string for the generic command adapter")
    run.add_argument("--max-budget-usd", type=float, help="Claude Code per-turn cap")
    run.add_argument(
        "--semantic-model",
        help="enable embedding scoring with this sentence-transformers model",
    )
    run.add_argument(
        "--redact-prompts",
        action="store_true",
        help="write prompt hashes instead of prompt text to JSONL",
    )

    summarize = subparsers.add_parser("summarize", help="summarize a JSONL event log")
    summarize.add_argument("events", type=Path)
    summarize.add_argument("--output", type=Path)

    subparsers.add_parser("doctor", help="show local adapter availability without secrets")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.subcommand == "validate":
            config = BenchmarkConfig.load(args.config)
            print(
                json.dumps(
                    {
                        "valid": True,
                        "scenarios": [scenario.id for scenario in config.scenarios],
                        "conditions": [condition.value for condition in config.conditions],
                        "repetitions": config.repetitions,
                    },
                    indent=2,
                )
            )
            return 0
        if args.subcommand == "doctor":
            print(json.dumps(_doctor(), indent=2, sort_keys=True))
            return 0
        if args.subcommand == "summarize":
            summary = summarize_events(args.events)
            rendered = json.dumps(summary, indent=2, sort_keys=True) + "\n"
            if args.output:
                args.output.write_text(rendered, encoding="utf-8")
            else:
                print(rendered, end="")
            return 0
        if args.subcommand == "run":
            config = BenchmarkConfig.load(args.config)
            if args.repetitions is not None:
                config = replace(config, repetitions=args.repetitions)
            if args.condition:
                config = replace(
                    config,
                    conditions=tuple(Condition(value) for value in args.condition),
                )
            adapter = _build_adapter(args)
            scorer = (
                SentenceTransformerScorer(args.semantic_model) if args.semantic_model else None
            )
            result = BenchmarkRunner(
                config,
                adapter,
                output_dir=args.output_dir,
                semantic_scorer=scorer,
                keep_prompts=not args.redact_prompts,
            ).run()
            print(
                json.dumps(
                    {
                        "run_id": result.run_id,
                        "events": str(result.events_path),
                        "summary": str(result.summary_path),
                    },
                    indent=2,
                )
            )
            return 0
    except (AdapterError, ConfigError, OSError, RuntimeError, ValueError) as exc:
        print(f"pink-elephant: {exc}", file=sys.stderr)
        return 2
    return 1


def _build_adapter(args: argparse.Namespace):
    if args.adapter == "echo":
        return EchoAdapter()
    if args.adapter in {"openai", "anthropic"} and not args.model:
        raise ConfigError(f"--model is required for the {args.adapter} adapter")
    if args.adapter == "openai":
        kwargs = {
            "timeout": args.timeout,
            "max_output_tokens": args.max_output_tokens,
        }
        if args.base_url:
            kwargs["base_url"] = args.base_url
        return OpenAIResponsesAdapter(args.model, **kwargs)
    if args.adapter == "anthropic":
        kwargs = {
            "timeout": args.timeout,
            "max_output_tokens": args.max_output_tokens,
        }
        if args.base_url:
            kwargs["base_url"] = args.base_url
        return AnthropicMessagesAdapter(args.model, **kwargs)
    if args.adapter == "codex":
        return CodexCLIAdapter(
            model=args.model,
            executable=args.executable or "codex",
            timeout=args.timeout,
        )
    if args.adapter == "claude":
        return ClaudeCLIAdapter(
            model=args.model,
            executable=args.executable or "claude",
            timeout=args.timeout,
            max_budget_usd=args.max_budget_usd,
        )
    if args.adapter == "command":
        if not args.command:
            raise ConfigError("--command is required for the command adapter")
        return CommandAdapter(args.command, model=args.model, timeout=args.timeout)
    raise AssertionError(f"unhandled adapter: {args.adapter}")


def _doctor() -> dict[str, object]:
    return {
        "codex": {"executable": shutil.which("codex"), "available": bool(shutil.which("codex"))},
        "claude": {
            "executable": shutil.which("claude"),
            "available": bool(shutil.which("claude")),
        },
        "openai": {"credential_configured": bool(os.environ.get("OPENAI_API_KEY"))},
        "anthropic": {"credential_configured": bool(os.environ.get("ANTHROPIC_API_KEY"))},
    }


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
