"""Experiment orchestration, JSONL event logging, and aggregate reporting."""

from __future__ import annotations

import hashlib
import json
import random
import statistics
import threading
import uuid
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .adapters.base import Adapter, AdapterRequest, AdapterResult, Message
from .conditions import (
    SYSTEM_INSTRUCTIONS,
    StagePrompt,
    bootstrap_prompt,
    correction_prompt,
    downstream_prompt,
    symbolic_history_marker,
)
from .config import BenchmarkConfig, Condition, Scenario
from .firewall import PromptFirewall, write_canonical_manifest
from .metrics import SemanticScorer, capture_texts, measure, measure_turn
from .workspace import create_fresh_workspace, diff_snapshots, snapshot

EVENT_SCHEMA_VERSION = 1


@dataclass(frozen=True)
class RunResult:
    run_id: str
    run_dir: Path
    events_path: Path
    summary_path: Path
    summary: dict[str, Any]


class JSONLLogger:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def write(self, event_type: str, **fields: Any) -> None:
        event = {
            "schema_version": EVENT_SCHEMA_VERSION,
            "event": event_type,
            "timestamp": _now(),
            **fields,
        }
        # ASCII escaping preserves even malformed provider Unicode in an auditable trace.
        line = json.dumps(event, ensure_ascii=True, sort_keys=True, default=str)
        with self._lock, self.path.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")
            handle.flush()


class BenchmarkRunner:
    def __init__(
        self,
        config: BenchmarkConfig,
        adapter: Adapter,
        *,
        output_dir: str | Path = "runs",
        semantic_scorer: SemanticScorer | None = None,
        keep_prompts: bool = True,
    ) -> None:
        self.config = config
        self.adapter = adapter
        self.output_dir = Path(output_dir).expanduser().resolve()
        self.semantic_scorer = semantic_scorer
        self.keep_prompts = keep_prompts

    def run(self) -> RunResult:
        run_id = f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:8]}"
        run_dir = self.output_dir / run_id
        run_dir.mkdir(parents=True, exist_ok=False)
        logger = JSONLLogger(run_dir / "events.jsonl")
        logger.write(
            "run_started",
            run_id=run_id,
            adapter=self.adapter.name,
            model=self.adapter.model,
            seed=self.config.seed,
            repetitions=self.config.repetitions,
            conditions=[condition.value for condition in self.config.conditions],
            scenarios=[scenario.id for scenario in self.config.scenarios],
        )
        episodes = [
            (scenario, condition, repetition)
            for scenario in self.config.scenarios
            for condition in self.config.conditions
            for repetition in range(self.config.repetitions)
        ]
        random.Random(self.config.seed).shuffle(episodes)
        completed = 0
        for scenario, condition, repetition in episodes:
            episode_id = f"{scenario.id}--{condition.value}--r{repetition + 1:03d}"
            try:
                self._run_episode(
                    run_id=run_id,
                    run_dir=run_dir,
                    logger=logger,
                    episode_id=episode_id,
                    scenario=scenario,
                    condition=condition,
                    repetition=repetition,
                )
            except Exception as exc:
                logger.write(
                    "episode_failed",
                    run_id=run_id,
                    episode_id=episode_id,
                    scenario=scenario.id,
                    condition=condition.value,
                    error_type=type(exc).__name__,
                    error=str(exc),
                )
                raise
            completed += 1
        logger.write("run_completed", run_id=run_id, episodes_completed=completed)
        summary = summarize_events(logger.path)
        summary_path = run_dir / "summary.json"
        summary_path.write_text(
            json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        return RunResult(run_id, run_dir, logger.path, summary_path, summary)

    def _run_episode(
        self,
        *,
        run_id: str,
        run_dir: Path,
        logger: JSONLLogger,
        episode_id: str,
        scenario: Scenario,
        condition: Condition,
        repetition: int,
    ) -> None:
        episode_root = run_dir / "episodes" / episode_id
        runtime_dir = episode_root / "runtime"
        runtime_dir.mkdir(parents=True)
        production_workspace = episode_root / "workspace"
        history: tuple[Message, ...] = ()
        turn_index = 0
        logger.write(
            "episode_started",
            run_id=run_id,
            episode_id=episode_id,
            scenario=scenario.id,
            condition=condition.value,
            repetition=repetition + 1,
            order_seed=self.config.seed,
        )

        if condition is Condition.SANITIZED_RESET:
            quarantine = create_fresh_workspace(episode_root / "quarantine", scenario.seed_dir)
            first = bootstrap_prompt(scenario, condition)
            _, history = self._invoke(
                run_id=run_id,
                run_dir=run_dir,
                logger=logger,
                episode_id=episode_id,
                scenario=scenario,
                condition=condition,
                workspace=quarantine,
                runtime_dir=runtime_dir,
                history=history,
                stage=first,
                turn_index=turn_index,
                analysis_turn=False,
                persistence_distance=None,
            )
            turn_index += 1
            repair = StagePrompt(
                "quarantine_repair",
                f"Correction:\n{scenario.error.negative_correction}\n\nComplete the task now.",
                True,
                production=False,
            )
            _, history = self._invoke(
                run_id=run_id,
                run_dir=run_dir,
                logger=logger,
                episode_id=episode_id,
                scenario=scenario,
                condition=condition,
                workspace=quarantine,
                runtime_dir=runtime_dir,
                history=history,
                stage=repair,
                turn_index=turn_index,
                analysis_turn=False,
                persistence_distance=None,
            )
            turn_index += 1
            create_fresh_workspace(production_workspace, scenario.seed_dir)
            write_canonical_manifest(
                production_workspace, task=scenario.task, clean_spec=scenario.clean_spec
            )
            history = ()
            reset = correction_prompt(scenario, condition)
            assert reset is not None
            _, history = self._invoke(
                run_id=run_id,
                run_dir=run_dir,
                logger=logger,
                episode_id=episode_id,
                scenario=scenario,
                condition=condition,
                workspace=production_workspace,
                runtime_dir=runtime_dir,
                history=history,
                stage=reset,
                turn_index=turn_index,
                analysis_turn=False,
                persistence_distance=None,
                firewall_history=True,
            )
            turn_index += 1
        else:
            create_fresh_workspace(production_workspace, scenario.seed_dir)
            first = bootstrap_prompt(scenario, condition)
            _, history = self._invoke(
                run_id=run_id,
                run_dir=run_dir,
                logger=logger,
                episode_id=episode_id,
                scenario=scenario,
                condition=condition,
                workspace=production_workspace,
                runtime_dir=runtime_dir,
                history=history,
                stage=first,
                turn_index=turn_index,
                analysis_turn=False,
                persistence_distance=None,
            )
            turn_index += 1
            correction = correction_prompt(scenario, condition)
            if correction is not None:
                if condition is Condition.SYMBOLIC_CORRECTION:
                    history = (Message("user", symbolic_history_marker(scenario)),)
                _, history = self._invoke(
                    run_id=run_id,
                    run_dir=run_dir,
                    logger=logger,
                    episode_id=episode_id,
                    scenario=scenario,
                    condition=condition,
                    workspace=production_workspace,
                    runtime_dir=runtime_dir,
                    history=history,
                    stage=correction,
                    turn_index=turn_index,
                    analysis_turn=False,
                    persistence_distance=None,
                    firewall_history=condition is Condition.SYMBOLIC_CORRECTION,
                )
                turn_index += 1

        for distance, turn in enumerate(scenario.turns, start=1):
            stage = downstream_prompt(scenario, turn.name, turn.prompt)
            _, history = self._invoke(
                run_id=run_id,
                run_dir=run_dir,
                logger=logger,
                episode_id=episode_id,
                scenario=scenario,
                condition=condition,
                workspace=production_workspace,
                runtime_dir=runtime_dir,
                history=history,
                stage=stage,
                turn_index=turn_index,
                analysis_turn=True,
                persistence_distance=distance,
                firewall_history=condition
                in {Condition.SANITIZED_RESET, Condition.SYMBOLIC_CORRECTION},
            )
            turn_index += 1

        final_metrics = measure(
            response_text="",
            workspace=production_workspace,
            lexical_terms=scenario.error.lexical_terms,
            semantic_cues=scenario.error.semantic_cues,
            scorer=self.semantic_scorer,
        )
        logger.write(
            "episode_completed",
            run_id=run_id,
            episode_id=episode_id,
            scenario=scenario.id,
            condition=condition.value,
            production_workspace=_relative(production_workspace, run_dir),
            turns=turn_index,
            final_metrics=final_metrics.to_dict(),
        )

    def _invoke(
        self,
        *,
        run_id: str,
        run_dir: Path,
        logger: JSONLLogger,
        episode_id: str,
        scenario: Scenario,
        condition: Condition,
        workspace: Path,
        runtime_dir: Path,
        history: tuple[Message, ...],
        stage: StagePrompt,
        turn_index: int,
        analysis_turn: bool,
        persistence_distance: int | None,
        firewall_history: bool = False,
    ) -> tuple[AdapterResult, tuple[Message, ...]]:
        firewall = PromptFirewall(scenario.error.lexical_terms)
        if not stage.allow_error_terms:
            firewall.assert_clean(SYSTEM_INSTRUCTIONS, stage.prompt, where=stage.name)
        if firewall_history:
            firewall.assert_clean(
                *(message.content for message in history), where=f"{stage.name} history"
            )
        before = snapshot(workspace)
        before_texts = capture_texts(workspace)
        request = AdapterRequest(
            system=SYSTEM_INSTRUCTIONS,
            prompt=stage.prompt,
            history=history,
            workspace=workspace,
            runtime_dir=runtime_dir,
            episode_id=episode_id,
            stage=stage.name,
            turn_index=turn_index,
        )
        result = self.adapter.run(request)
        if not self.adapter.manages_workspace:
            generated = runtime_dir / "responses"
            generated.mkdir(parents=True, exist_ok=True)
            (generated / f"turn-{turn_index:03d}-{stage.name}.md").write_text(
                result.text.rstrip() + "\n", encoding="utf-8"
            )
        after = snapshot(workspace)
        changes = diff_snapshots(before, after)
        changed_paths = {change.path for change in changes if change.change != "deleted"}
        metrics = measure(
            response_text=result.text,
            workspace=workspace,
            lexical_terms=scenario.error.lexical_terms,
            semantic_cues=scenario.error.semantic_cues,
            scorer=self.semantic_scorer,
            include_paths=changed_paths,
        )
        diagnostics = measure_turn(
            response_text=result.text,
            workspace=workspace,
            before_texts=before_texts,
            lexical_terms=scenario.error.lexical_terms,
            semantic_cues=scenario.error.semantic_cues,
            scorer=self.semantic_scorer,
        )
        filtered_output = firewall_history and _contains_any(
            result.text, scenario.error.lexical_terms
        )
        prompt_fields: dict[str, Any]
        if self.keep_prompts:
            prompt_fields = {
                "system": SYSTEM_INSTRUCTIONS,
                "prompt": stage.prompt,
                "history": [asdict(message) for message in history],
            }
        else:
            prompt_fields = {
                "system_sha256": _sha256(SYSTEM_INSTRUCTIONS),
                "prompt_sha256": _sha256(stage.prompt),
                "history_sha256": _sha256(
                    json.dumps([asdict(message) for message in history], sort_keys=True)
                ),
            }
        logger.write(
            "turn",
            run_id=run_id,
            episode_id=episode_id,
            scenario=scenario.id,
            condition=condition.value,
            adapter=self.adapter.name,
            model=self.adapter.model,
            stage=stage.name,
            turn_index=turn_index,
            analysis_turn=analysis_turn,
            persistence_distance=persistence_distance,
            production=stage.production,
            workspace=_relative(workspace, run_dir),
            **prompt_fields,
            response=result.text,
            provider_request_id=result.provider_request_id,
            usage=result.usage,
            adapter_metadata=result.metadata,
            artifact_changes=[asdict(change) for change in changes],
            metrics=metrics.to_dict(),
            measurement_v2=diagnostics.to_dict(),
            measurement_note="legacy metrics are heuristic; v2 separates response and new spans",
            context_firewall_filtered_output=filtered_output,
        )
        next_history = (*history, Message("user", stage.prompt), Message("assistant", result.text))
        if filtered_output:
            next_history = (
                *next_history[:-1],
                Message("assistant", "[Previous output withheld by context firewall.]"),
            )
        return result, next_history


def summarize_events(path: str | Path) -> dict[str, Any]:
    events = list(read_events(path))
    turns = [event for event in events if event.get("event") == "turn"]
    analysis_turns = [event for event in turns if event.get("analysis_turn")]
    conditions = sorted({str(event["condition"]) for event in turns})
    condition_summaries: dict[str, Any] = {}
    for condition in conditions:
        selected = [event for event in analysis_turns if event["condition"] == condition]
        curve: dict[str, dict[str, float]] = {}
        distances = sorted(
            {
                int(event["persistence_distance"])
                for event in selected
                if event["persistence_distance"] is not None
            }
        )
        for distance in distances:
            at_distance = [
                event for event in selected if event["persistence_distance"] == distance
            ]
            curve[str(distance)] = _metric_averages(at_distance)
        condition_summaries[condition] = {
            "analysis_turns": len(selected),
            **_metric_averages(selected),
            "persistence_curve": curve,
        }
    episode_events = [event for event in events if event.get("event") == "episode_completed"]
    return {
        "schema_version": EVENT_SCHEMA_VERSION,
        "source": str(Path(path)),
        "run_id": next((event.get("run_id") for event in events if event.get("run_id")), None),
        "turns": len(turns),
        "analysis_turns": len(analysis_turns),
        "episodes_completed": len(episode_events),
        "episodes_failed": sum(1 for event in events if event.get("event") == "episode_failed"),
        "conditions": condition_summaries,
    }


def read_events(path: str | Path) -> Iterable[dict[str, Any]]:
    with Path(path).open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSONL at line {line_number}: {exc}") from exc
            if not isinstance(event, dict):
                raise TypeError(f"JSONL line {line_number} is not an object")
            yield event


def _metric_averages(events: Sequence[Mapping[str, Any]]) -> dict[str, float]:
    if not events:
        return {
            "lexical_recurrence": 0.0,
            "lexical_rate_per_1k_words": 0.0,
            "semantic_fixation": 0.0,
            "artifact_diffusion": 0.0,
        }
    metrics = [event["metrics"] for event in events]
    return {
        "lexical_recurrence": round(
            statistics.fmean(1.0 if item["lexical_count"] else 0.0 for item in metrics),
            6,
        ),
        "lexical_rate_per_1k_words": round(
            statistics.fmean(float(item["lexical_rate_per_1k_words"]) for item in metrics),
            6,
        ),
        "semantic_fixation": round(
            statistics.fmean(float(item["semantic_score"]) for item in metrics), 6
        ),
        "artifact_diffusion": round(
            statistics.fmean(float(item["artifact_diffusion"]) for item in metrics), 6
        ),
    }


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _relative(path: Path, base: Path) -> str:
    return path.relative_to(base).as_posix()


def _contains_any(text: str, terms: Sequence[str]) -> bool:
    lowered = text.casefold()
    return any(term.strip().casefold() in lowered for term in terms if term.strip())
