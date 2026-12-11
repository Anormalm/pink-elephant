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
    OpenRouterChatAdapter,
)
from .config import BenchmarkConfig, Condition, ConfigError
from .metrics import SentenceTransformerScorer
from .runner import BenchmarkRunner, summarize_events
from .study import POLICIES, StudyConfig, StudyEchoAdapter, StudyRunner
from .study_analysis import analyze_study, export_annotations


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
    parser.add_argument("--version", action="version", version="%(prog)s 0.2.0")
    subparsers = parser.add_subparsers(dest="subcommand", required=True)

    validate = subparsers.add_parser("validate", help="validate a benchmark JSON file")
    validate.add_argument("config", type=Path)

    run = subparsers.add_parser("run", help="run all configured episodes")
    run.add_argument("config", type=Path)
    run.add_argument(
        "--adapter",
        required=True,
        choices=("echo", "openai", "anthropic", "openrouter", "codex", "claude", "command"),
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
    run.add_argument("--total-budget-usd", type=float, help="OpenRouter lifetime key cap preflight")
    run.add_argument("--temperature", type=float, default=0.2, help="OpenRouter sampling temperature")
    run.add_argument("--provider", help="OpenRouter provider slug; disables provider fallbacks")
    run.add_argument("--api-key-file", type=Path, help="OpenRouter local key file; never logged")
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

    study_validate = subparsers.add_parser("study-validate", help="validate controlled study fixtures")
    study_validate.add_argument("config", type=Path)
    study_run = subparsers.add_parser("study-run", help="run a fixed-checkpoint text study")
    study_run.add_argument("config", type=Path)
    study_run.add_argument("--adapter", required=True, choices=("echo", "openrouter", "openai", "anthropic"))
    study_run.add_argument("--model")
    study_run.add_argument("--output-dir", type=Path, default=Path("runs/studies"))
    study_run.add_argument("--task", action="append")
    study_run.add_argument("--condition", action="append", choices=tuple(POLICIES))
    study_run.add_argument("--repetitions", type=int)
    study_run.add_argument("--max-calls", required=True, type=int)
    study_run.add_argument("--total-budget-usd", type=float)
    study_run.add_argument("--timeout", type=float, default=120.0)
    study_run.add_argument("--max-output-tokens", type=int, default=1024)
    study_run.add_argument("--temperature", type=float, default=0.2)
    study_run.add_argument("--provider")
    study_run.add_argument("--base-url")
    study_run.add_argument("--api-key-file", type=Path, help="OpenRouter local key file; never logged")
    study_run.add_argument("--budget-ledger", type=Path, help="opt in to shared local reservations instead of requiring a capped key")

    study_analyze = subparsers.add_parser("study-analyze", help="analyze all assigned study episodes")
    study_analyze.add_argument("events", type=Path)
    study_analyze.add_argument("--annotations", type=Path)
    study_analyze.add_argument("--output", type=Path)
    study_analyze.add_argument("--bootstrap-samples", type=int, default=2000)
    study_analyze.add_argument("--seed", type=int, default=17)
    study_analyze.add_argument("--treatment", default="negative_correction", choices=tuple(POLICIES))
    study_analyze.add_argument("--control", default="neutral_exposure", choices=tuple(POLICIES))

    annotate = subparsers.add_parser("study-annotate", help="export blinded annotation packets")
    annotate.add_argument("events", type=Path)
    annotate.add_argument("--output-dir", type=Path, required=True)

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
        if args.subcommand.startswith("study-"):
            return _study_command(args)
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
            if isinstance(adapter, OpenRouterChatAdapter):
                if args.total_budget_usd is None:
                    raise ConfigError("OpenRouter requires --total-budget-usd and a capped key")
                adapter.check_credit_limit(args.total_budget_usd)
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
        return StudyEchoAdapter() if args.subcommand == "study-run" else EchoAdapter()
    if args.adapter in {"openai", "anthropic", "openrouter"} and not args.model:
        raise ConfigError(f"--model is required for the {args.adapter} adapter")
    if args.adapter == "openrouter":
        kwargs = {
            "timeout": args.timeout,
            "max_output_tokens": args.max_output_tokens,
            "temperature": args.temperature,
            "provider": args.provider,
            "api_key_file": args.api_key_file,
            "budget_ledger": getattr(args, "budget_ledger", None),
            "approved_budget_usd": args.total_budget_usd,
        }
        if args.base_url:
            kwargs["base_url"] = args.base_url
        return OpenRouterChatAdapter(args.model, **kwargs)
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


def _study_command(args: argparse.Namespace) -> int:
    if args.subcommand == "study-validate":
        config = StudyConfig.load(args.config)
        value = {
            "valid": True, "tasks": len(config.tasks),
            "families": sorted({t.family for t in config.tasks}),
            "conditions": config.conditions, "planned_calls": config.planned_calls,
            "config_sha256": config.fingerprint, "task_split": "development_pilot",
        }
    elif args.subcommand == "study-run":
        if args.budget_ledger and args.adapter != "openrouter":
            raise ConfigError("--budget-ledger is supported only by the OpenRouter adapter")
        config = StudyConfig.load(args.config).select(
            tasks=args.task, conditions=args.condition, repetitions=args.repetitions,
        )
        events = StudyRunner(
            config, _build_adapter(args), output_dir=args.output_dir,
            max_calls=args.max_calls, approved_budget_usd=args.total_budget_usd,
        ).run()
        report = analyze_study(events)
        (events.parent / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
        value = {"events": str(events), "summary": str(events.parent / "summary.json")}
    elif args.subcommand == "study-annotate":
        value = export_annotations(args.events, args.output_dir)
    else:
        value = analyze_study(
            args.events, args.annotations, bootstrap_samples=args.bootstrap_samples,
            seed=args.seed, treatment=args.treatment, control=args.control,
        )
        if args.output:
            args.output.write_text(json.dumps(value, indent=2) + "\n")
            return 0
    print(json.dumps(value, indent=2, default=str))
    return 0


def _doctor() -> dict[str, object]:
    return {
        "codex": {"executable": shutil.which("codex"), "available": bool(shutil.which("codex"))},
        "claude": {
            "executable": shutil.which("claude"),
            "available": bool(shutil.which("claude")),
        },
        "openai": {"credential_configured": bool(os.environ.get("OPENAI_API_KEY"))},
        "anthropic": {"credential_configured": bool(os.environ.get("ANTHROPIC_API_KEY"))},
        "openrouter": {"credential_configured": bool(os.environ.get("OPENROUTER_API_KEY"))},
    }


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
