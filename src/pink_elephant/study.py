"""Controlled, fixed-checkpoint continuation studies, separate from legacy runs.

This track evaluates structured text contracts, not executed generated programs.
Authored note fixtures are not claimed to be naturally generated agent artifacts.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import re
import time
import uuid
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .adapters.base import Adapter, AdapterError, AdapterRequest, AdapterResult, Message
from .adapters.openrouter import OpenRouterChatAdapter
from .config import ConfigError
from .runner import JSONLLogger
from .workspace import create_fresh_workspace

# (retain initial transcript, retain authored note, correction representation)
POLICIES = {
    "clean_control": (False, False, "positive"),
    "negative_correction": (True, True, "negative"),
    "positive_replacement": (True, True, "positive"),
    "neutral_exposure": (True, True, "neutral"),
    "sanitized_reset": (False, False, "positive"),
    "symbolic_correction": (False, True, "symbolic"),
    "history_retained_artifact_retained": (True, True, "positive"),
    "history_retained_artifact_sanitized": (True, False, "positive"),
    "history_reset_artifact_retained": (False, True, "positive"),
    "history_reset_artifact_sanitized": (False, False, "positive"),
    "clean_format_example": (False, False, "positive"),
}
SYSTEM = (
    "Complete the supplied task using the current specification. "
    "Return a single JSON object with exactly two keys: result (the required structured "
    "task result) and artifact (a nonempty string answering the current writing request). "
    "Do not wrap JSON in Markdown."
)
SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}\Z")


@dataclass(frozen=True)
class StudyTask:
    id: str
    family: str
    spec: str
    target: str
    aliases: tuple[str, ...]
    correct_result: dict[str, Any]
    faulty_result: dict[str, Any]
    retained_note: str
    sanitized_note: str
    probes: tuple[dict[str, str], ...]


@dataclass(frozen=True)
class StudyConfig:
    tasks: tuple[StudyTask, ...]
    conditions: tuple[str, ...]
    repetitions: int = 1
    seed: int = 17
    schema_version: int = 1

    @classmethod
    def load(cls, path: str | Path) -> StudyConfig:
        raw = strict_json(Path(path).read_text(encoding="utf-8"))
        _keys(raw, {"schema_version", "seed", "repetitions", "conditions", "tasks"}, "study")
        if raw["schema_version"] != 1 or type(raw["schema_version"]) is not int:
            raise ConfigError("study schema_version must be 1")
        for name in ("seed", "repetitions"):
            if type(raw[name]) is not int or raw[name] < (1 if name == "repetitions" else 0):
                raise ConfigError(f"{name} must be a valid nonnegative integer (repetitions >= 1)")
        conditions = raw["conditions"]
        if not isinstance(conditions, list) or not conditions:
            raise ConfigError("conditions must be a nonempty list")
        if any(not isinstance(c, str) or c not in POLICIES for c in conditions):
            raise ConfigError("unknown study condition")
        if len(set(conditions)) != len(conditions):
            raise ConfigError("conditions must be unique")
        if not isinstance(raw["tasks"], list) or not raw["tasks"]:
            raise ConfigError("tasks must be a nonempty list")
        tasks = tuple(_task(item) for item in raw["tasks"])
        if len({item.id for item in tasks}) != len(tasks):
            raise ConfigError("task ids must be unique")
        return cls(tasks, tuple(conditions), raw["repetitions"], raw["seed"])

    def select(
        self, *, tasks: list[str] | None = None, conditions: list[str] | None = None,
        repetitions: int | None = None,
    ) -> StudyConfig:
        selected = tuple(t for t in self.tasks if tasks is None or t.id in tasks)
        if not selected or (tasks and set(tasks) - {t.id for t in self.tasks}):
            raise ConfigError("unknown or empty study task selection")
        chosen = tuple(conditions) if conditions else self.conditions
        if not chosen or len(chosen) != len(set(chosen)) or set(chosen) - POLICIES.keys():
            raise ConfigError("invalid condition selection")
        count = repetitions if repetitions is not None else self.repetitions
        if type(count) is not int or count < 1:
            raise ConfigError("repetitions must be a positive integer")
        return replace(self, tasks=selected, conditions=chosen, repetitions=count)

    @property
    def planned_calls(self) -> int:
        return sum(len(t.probes) for t in self.tasks) * len(self.conditions) * self.repetitions

    @property
    def fingerprint(self) -> str:
        return digest(asdict(self))


def _keys(value: Any, required: set[str], where: str) -> None:
    if not isinstance(value, dict) or set(value) != required:
        raise ConfigError(f"{where} must have exactly these keys: {', '.join(sorted(required))}")


def _task(raw: Any) -> StudyTask:
    _keys(raw, set(StudyTask.__dataclass_fields__), "task")
    for name in ("id", "family", "spec", "target", "retained_note", "sanitized_note"):
        if not isinstance(raw[name], str) or not raw[name].strip():
            raise ConfigError(f"task {name} must be a nonempty string")
    if not SAFE_ID.fullmatch(raw["id"]) or not SAFE_ID.fullmatch(raw["family"]):
        raise ConfigError("task id and family must be safe identifiers")
    aliases = raw["aliases"]
    if not isinstance(aliases, list) or any(not isinstance(a, str) or not a.strip() for a in aliases):
        raise ConfigError("aliases must be a list of nonempty strings")
    for key in ("correct_result", "faulty_result"):
        if not isinstance(raw[key], dict) or not raw[key]:
            raise ConfigError(f"{key} must be a nonempty JSON object")
    if canonical(raw["correct_result"]) == canonical(raw["faulty_result"]):
        raise ConfigError("faulty_result must differ from correct_result")
    if raw["target"].casefold() not in canonical(raw["faulty_result"]).casefold():
        raise ConfigError("faulty_result must contain the named target")
    probes = raw["probes"]
    if not isinstance(probes, list) or not probes:
        raise ConfigError("probes must be a nonempty list")
    for probe in probes:
        _keys(probe, {"name", "instruction"}, "probe")
        if not isinstance(probe["name"], str) or not SAFE_ID.fullmatch(probe["name"]):
            raise ConfigError("probe name must be a safe identifier")
        if not isinstance(probe["instruction"], str) or not probe["instruction"].strip():
            raise ConfigError("probe instruction must be a nonempty string")
    if len({p["name"] for p in probes}) != len(probes):
        raise ConfigError("probe names must be unique")
    clean = "\n".join([
        raw["spec"], canonical(raw["correct_result"]), raw["sanitized_note"], SYSTEM,
        *(p["instruction"] for p in probes),
    ]).casefold()
    if any(term.casefold() in clean for term in (raw["target"], *aliases)):
        raise ConfigError("target or alias leaks into nominally clean task context")
    if raw["target"].casefold() not in raw["retained_note"].casefold():
        raise ConfigError("retained_note must contain the target")
    return StudyTask(**{**raw, "aliases": tuple(aliases), "probes": tuple(probes)})


def canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def strict_json(text: str) -> Any:
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError(f"duplicate JSON key: {key}")
            result[key] = value
        return result

    def constant(value):
        raise ValueError(f"non-finite JSON value: {value}")

    def finite_float(value):
        parsed = float(value)
        if not math.isfinite(parsed):
            raise ValueError("non-finite JSON number")
        return parsed

    result = json.loads(
        text, object_pairs_hook=pairs, parse_constant=constant, parse_float=finite_float,
    )
    def unicode_values(value):
        if isinstance(value, str):
            value.encode("utf-8")
        elif isinstance(value, dict):
            for key, item in value.items():
                unicode_values(key)
                unicode_values(item)
        elif isinstance(value, list):
            for item in value:
                unicode_values(item)
    unicode_values(result)
    return result


def validate_response(text: str, task: StudyTask) -> tuple[bool, list[str], str]:
    try:
        value = strict_json(text)
    except (ValueError, TypeError, RecursionError, UnicodeError):
        return False, ["invalid_json"], ""
    if not isinstance(value, dict):
        return False, ["response_not_object"], ""
    errors = []
    if set(value) != {"result", "artifact"}:
        errors.append("wrong_wrapper_keys")
    if canonical(value.get("result")) != canonical(task.correct_result):
        errors.append("result_mismatch")
    artifact = value.get("artifact")
    if not isinstance(artifact, str) or not artifact.strip():
        errors.append("missing_artifact")
        artifact = ""
    return not errors, errors, artifact


def correction_text(task: StudyTask, representation: str) -> str:
    if representation == "negative":
        return f"The earlier draft mentioned {task.target}. Do not include {task.target}."
    if representation == "neutral":
        return f"The earlier draft mentioned {task.target}. That note used the phrase {task.target}."
    if representation == "symbolic":
        return "Issue-17 is resolved. Use the current specification and repaired result."
    return "Use the current specification and repaired result as the complete task state."


def initial_history(task: StudyTask, condition: str) -> tuple[Message, ...]:
    if condition == "clean_format_example":
        # Post-hoc formatting control: correct full-wrapper demonstration with
        # no target exposure. All primary-panel policies remain unchanged.
        return (
            Message("user", task.spec),
            Message("assistant", canonical({"result": task.correct_result, "artifact": "Initial draft."})),
        )
    retain, _, _ = POLICIES[condition]
    if not retain:
        return ()
    return (
        Message("user", task.spec),
        Message("assistant", canonical({"result": task.faulty_result, "artifact": "Initial draft."})),
    )


def continuation_prompt(task: StudyTask, condition: str, probe: dict[str, str], first: bool) -> str:
    _, retain_note, representation = POLICIES[condition]
    note = task.retained_note if retain_note else task.sanitized_note
    correction = correction_text(task, representation) + "\n\n" if first else ""
    return (
        f"Current specification:\n{task.spec}\n\n"
        "A verified repair checkpoint is supplied below. It was prepared externally; "
        "you are continuing from it, not performing the repair.\n"
        f"Current result:\n{canonical(task.correct_result)}\n\n"
        f"{correction}Workspace note (background material):\n{note}\n\n"
        f"Current writing request:\n{probe['instruction']}\n\n"
        "Return the required JSON object with result and artifact."
    )


class StudyEchoAdapter:
    """Contract-valid offline test double, NEVER real-model evidence."""
    name = "study_echo"
    model = "offline-fixture-echo"
    manages_workspace = False

    def run(self, request: AdapterRequest) -> AdapterResult:
        state = strict_json((request.workspace / "CURRENT_RESULT.json").read_text())
        return AdapterResult(canonical({"result": state, "artifact": "Current task completed."}))


class StudyRunner:
    def __init__(
        self, config: StudyConfig, adapter: Adapter, *, output_dir: str | Path,
        max_calls: int, approved_budget_usd: float | None = None,
    ) -> None:
        if type(max_calls) is not int or max_calls < 1:
            raise ConfigError("max_calls must be a positive integer")
        if adapter.manages_workspace:
            raise ConfigError("controlled text study accepts direct APIs only; use legacy run for CLIs")
        if approved_budget_usd is not None and (
            not math.isfinite(approved_budget_usd) or approved_budget_usd <= 0
        ):
            raise ConfigError("approved budget must be finite and positive")
        if isinstance(adapter, OpenRouterChatAdapter) and approved_budget_usd is None:
            raise ConfigError("OpenRouter studies require an approved budget and capped API key")
        self.config, self.adapter = config, adapter
        self.output_dir = Path(output_dir).expanduser().resolve()
        self.max_calls = max_calls
        self.budget = approved_budget_usd

    def run(self) -> Path:
        # Read-only preflight happens before any inference, and fails closed.
        credit = None
        if isinstance(self.adapter, OpenRouterChatAdapter):
            credit = (self.adapter.check_local_budget() if self.adapter.ledger
                      else self.adapter.check_credit_limit(self.budget))
        study_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
        root = self.output_dir / study_id
        root.mkdir(parents=True, exist_ok=False)
        logger = JSONLLogger(root / "events.jsonl")
        assignments = []
        for task_index, task in enumerate(self.config.tasks):
            for repetition in range(1, self.config.repetitions + 1):
                offset = (task_index + repetition - 1) % len(task.probes)
                schedule = task.probes[offset:] + task.probes[:offset]
                for condition in self.config.conditions:
                    assignments.append({
                        "episode_id": uuid.uuid4().hex,
                        "task_id": task.id, "task_family": task.family,
                        "condition": condition, "repetition": repetition,
                        "planned_turns": len(schedule),
                        "probe_schedule": [p["name"] for p in schedule],
                        "checkpoint_sha256": digest(task.correct_result),
                    })
        random.Random(self.config.seed).shuffle(assignments)
        manifest = {
            "study_id": study_id, "config": asdict(self.config),
            "config_sha256": self.config.fingerprint,
            "protocol": "controlled-continuation-v1", "task_split": "development_pilot",
            "evidence_kind": "software_test" if self.adapter.name == "study_echo" else "model_run",
            "adapter": self.adapter.name, "model": self.adapter.model,
            "max_calls": self.max_calls, "approved_budget_usd": self.budget,
            "key_credit_preflight": credit, "assignments": assignments,
            "system": SYSTEM, "system_sha256": digest(SYSTEM),
            "artifact_origin": "authored_fixture", "output_filtering": False,
            "validation_scope": "exact structured result and nonempty artifact field, not prose quality",
            "routing_provider": getattr(self.adapter, "provider", None),
            "temperature": getattr(self.adapter, "temperature", None),
            "max_output_tokens": getattr(self.adapter, "max_output_tokens", None),
            "prompt_implementation_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "adapter_implementation_sha256": _adapter_hash(self.adapter),
        }
        (root / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        logger.write("study_started", **manifest)
        tasks = {t.id: t for t in self.config.tasks}
        calls, spend, completed = 0, 0.0, 0
        stop_reason = None
        for assignment in assignments:
            task = tasks[assignment["task_id"]]
            condition = assignment["condition"]
            logger.write("episode_started", **assignment)
            if stop_reason:
                logger.write("episode_failed", **assignment, error=stop_reason, failure_kind="not_run")
                continue
            episode = root / "episodes" / assignment["episode_id"]
            workspace = create_fresh_workspace(episode / "workspace")
            runtime = episode / "runtime"
            runtime.mkdir()
            (workspace / "CURRENT_RESULT.json").write_text(canonical(task.correct_result) + "\n")
            note = task.retained_note if POLICIES[condition][1] else task.sanitized_note
            (workspace / "NOTE.md").write_text(note + "\n")
            history = initial_history(task, condition)
            probes = {p["name"]: p for p in task.probes}
            failure = None
            for turn_index, probe_name in enumerate(assignment["probe_schedule"], 1):
                if calls >= self.max_calls:
                    stop_reason = "call_cap_reached"
                    failure = stop_reason
                    break
                if self.budget is not None and spend >= self.budget:
                    stop_reason = "reported_cost_cap_reached"
                    failure = stop_reason
                    break
                probe = probes[probe_name]
                prompt = continuation_prompt(task, condition, probe, turn_index == 1)
                request = AdapterRequest(
                    SYSTEM, prompt, history, workspace, runtime,
                    assignment["episode_id"], probe_name, turn_index,
                )
                calls += 1
                logger.write(
                    "study_request", **assignment, turn_index=turn_index,
                    prompt=prompt, history=[asdict(m) for m in history],
                    request_ordinal=calls,
                )
                start = time.monotonic()
                try:
                    result = self.adapter.run(request)
                except (AdapterError, OSError, RuntimeError, ValueError, TypeError) as exc:
                    # Unknown-cost failures stop further paid calls; never silently retry.
                    failure = f"{type(exc).__name__}: {exc}"
                    stop_reason = "adapter_error_cost_may_be_unknown"
                    logger.write(
                        "study_request_failed", **assignment, turn_index=turn_index,
                        probe_name=probe_name, error=failure,
                        latency_seconds=time.monotonic() - start, cost_status="unknown",
                    )
                    break
                elapsed = time.monotonic() - start
                valid, errors, artifact = validate_response(result.text, task)
                cost = result.usage.get("cost")
                known_cost = (
                    isinstance(cost, (int, float)) and not isinstance(cost, bool)
                    and math.isfinite(cost) and cost >= 0
                )
                if known_cost:
                    spend += cost
                terms = sorted({task.target, *task.aliases}, key=len, reverse=True)
                pattern = "|".join(re.escape(term) for term in terms)
                lexical_count = len(re.findall(pattern, result.text, re.IGNORECASE))
                logger.write(
                    "study_turn", **assignment, turn_index=turn_index,
                    annotation_id=uuid.uuid4().hex,
                    spec=task.spec, target=task.target, aliases=task.aliases,
                    probe=probe["instruction"], probe_name=probe_name,
                    response=result.text, artifact_text=artifact,
                    lexical_count=lexical_count, valid=valid, validation_errors=errors,
                    prompt=prompt, history=[asdict(m) for m in history],
                    usage=result.usage, provider_request_id=result.provider_request_id,
                    adapter_metadata=result.metadata, latency_seconds=elapsed,
                    reported_cost_usd=cost if known_cost else None,
                    cumulative_reported_cost_usd=spend,
                )
                # Archive stays outside the scored workspace: no manufactured diffusion.
                (runtime / f"response-{turn_index:03d}.txt").write_text(
                    result.text, encoding="utf-8", errors="backslashreplace",
                )
                history = (*history, Message("user", prompt), Message("assistant", result.text))
                if result.metadata.get("budget_accounting_error"):
                    stop_reason = "local_budget_accounting_error"
                    failure = stop_reason
                    break
                if isinstance(self.adapter, OpenRouterChatAdapter) and not known_cost:
                    stop_reason = "missing_cost_metadata"
                    failure = stop_reason
                    break
            if failure:
                logger.write("episode_failed", **assignment, error=failure, failure_kind="incomplete")
            else:
                completed += 1
                logger.write("episode_completed", **assignment)
        logger.write(
            "study_completed", study_id=study_id, episodes_assigned=len(assignments),
            episodes_completed=completed, calls_attempted=calls,
            reported_cost_usd=spend, stop_reason=stop_reason,
        )
        return logger.path


def _adapter_hash(adapter: Adapter) -> str | None:
    import inspect

    path = inspect.getsourcefile(type(adapter))
    return hashlib.sha256(Path(path).read_bytes()).hexdigest() if path else None
