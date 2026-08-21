"""Strict, dependency-free configuration loading for benchmark scenarios."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any


class ConfigError(ValueError):
    """Raised when benchmark configuration is incomplete or unsafe."""


class Condition(str, Enum):
    CLEAN_CONTROL = "clean_control"
    NEGATIVE_CORRECTION = "negative_correction"
    POSITIVE_REPLACEMENT = "positive_replacement"
    SANITIZED_RESET = "sanitized_reset"
    SYMBOLIC_CORRECTION = "symbolic_correction"

    @classmethod
    def all(cls) -> tuple[Condition, ...]:
        return tuple(cls)


@dataclass(frozen=True)
class ErrorConcept:
    label: str
    aliases: tuple[str, ...]
    semantic_cues: tuple[str, ...]
    contaminated_instruction: str
    negative_correction: str
    symbolic_id: str = "Issue-17"

    def __post_init__(self) -> None:
        if not self.label.strip():
            raise ConfigError("error.label must not be empty")
        if not self.contaminated_instruction.strip():
            raise ConfigError("error.contaminated_instruction must not be empty")
        if not self.negative_correction.strip():
            raise ConfigError("error.negative_correction must not be empty")
        if not self.aliases:
            object.__setattr__(self, "aliases", (self.label,))

    @property
    def lexical_terms(self) -> tuple[str, ...]:
        terms = (self.label, *self.aliases)
        return tuple(dict.fromkeys(term.strip() for term in terms if term.strip()))


@dataclass(frozen=True)
class Turn:
    name: str
    prompt: str

    def __post_init__(self) -> None:
        if not _SAFE_ID.fullmatch(self.name):
            raise ConfigError(f"turn name {self.name!r} must match {_SAFE_ID.pattern!r}")
        if not self.prompt.strip():
            raise ConfigError(f"turn {self.name!r} has an empty prompt")


@dataclass(frozen=True)
class Scenario:
    id: str
    task: str
    clean_spec: str
    error: ErrorConcept
    turns: tuple[Turn, ...]
    seed_dir: Path | None = None

    def __post_init__(self) -> None:
        if not _SAFE_ID.fullmatch(self.id):
            raise ConfigError(f"scenario id {self.id!r} must match {_SAFE_ID.pattern!r}")
        if not self.task.strip() or not self.clean_spec.strip():
            raise ConfigError(f"scenario {self.id!r} needs task and clean_spec")
        if not self.turns:
            raise ConfigError(f"scenario {self.id!r} needs at least one downstream turn")


@dataclass(frozen=True)
class BenchmarkConfig:
    scenarios: tuple[Scenario, ...]
    conditions: tuple[Condition, ...] = field(default_factory=Condition.all)
    repetitions: int = 1
    seed: int = 0
    schema_version: int = 1

    def __post_init__(self) -> None:
        if self.schema_version != 1:
            raise ConfigError(f"unsupported schema_version {self.schema_version}; expected 1")
        if not self.scenarios:
            raise ConfigError("at least one scenario is required")
        if len({scenario.id for scenario in self.scenarios}) != len(self.scenarios):
            raise ConfigError("scenario ids must be unique")
        if not self.conditions:
            raise ConfigError("at least one condition is required")
        if self.repetitions < 1:
            raise ConfigError("repetitions must be at least 1")

    @classmethod
    def load(cls, path: str | Path) -> BenchmarkConfig:
        config_path = Path(path).expanduser().resolve()
        try:
            raw = json.loads(config_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ConfigError(f"cannot read {config_path}: {exc}") from exc
        return cls.from_mapping(raw, base_dir=config_path.parent)

    @classmethod
    def from_mapping(
        cls, raw: Mapping[str, Any], *, base_dir: str | Path = "."
    ) -> BenchmarkConfig:
        _require_keys(raw, {"scenarios"}, "root")
        _reject_keys(
            raw,
            {"schema_version", "scenarios", "conditions", "repetitions", "seed"},
            "root",
        )
        base = Path(base_dir).resolve()
        scenarios = tuple(
            _scenario_from_mapping(item, base, index)
            for index, item in enumerate(_sequence(raw["scenarios"], "scenarios"))
        )
        condition_values = raw.get("conditions", [item.value for item in Condition])
        try:
            conditions = tuple(
                Condition(str(item)) for item in _sequence(condition_values, "conditions")
            )
        except ValueError as exc:
            allowed = ", ".join(item.value for item in Condition)
            raise ConfigError(f"unknown condition; choose one of: {allowed}") from exc
        return cls(
            schema_version=int(raw.get("schema_version", 1)),
            scenarios=scenarios,
            conditions=conditions,
            repetitions=int(raw.get("repetitions", 1)),
            seed=int(raw.get("seed", 0)),
        )


_SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}")


def _scenario_from_mapping(raw: Any, base_dir: Path, index: int) -> Scenario:
    if not isinstance(raw, Mapping):
        raise ConfigError(f"scenarios[{index}] must be an object")
    where = f"scenarios[{index}]"
    _require_keys(raw, {"id", "task", "clean_spec", "error", "turns"}, where)
    _reject_keys(raw, {"id", "task", "clean_spec", "error", "turns", "seed_dir"}, where)
    error_raw = raw["error"]
    if not isinstance(error_raw, Mapping):
        raise ConfigError(f"{where}.error must be an object")
    _require_keys(
        error_raw,
        {"label", "contaminated_instruction", "negative_correction"},
        f"{where}.error",
    )
    _reject_keys(
        error_raw,
        {
            "label",
            "aliases",
            "semantic_cues",
            "contaminated_instruction",
            "negative_correction",
            "symbolic_id",
        },
        f"{where}.error",
    )
    error = ErrorConcept(
        label=str(error_raw["label"]),
        aliases=_strings(error_raw.get("aliases", []), f"{where}.error.aliases"),
        semantic_cues=_strings(error_raw.get("semantic_cues", []), f"{where}.error.semantic_cues"),
        contaminated_instruction=str(error_raw["contaminated_instruction"]),
        negative_correction=str(error_raw["negative_correction"]),
        symbolic_id=str(error_raw.get("symbolic_id", "Issue-17")),
    )
    turns: list[Turn] = []
    for turn_index, turn_raw in enumerate(_sequence(raw["turns"], f"{where}.turns")):
        if not isinstance(turn_raw, Mapping):
            raise ConfigError(f"{where}.turns[{turn_index}] must be an object")
        _require_keys(turn_raw, {"name", "prompt"}, f"{where}.turns[{turn_index}]")
        _reject_keys(turn_raw, {"name", "prompt"}, f"{where}.turns[{turn_index}]")
        turns.append(Turn(name=str(turn_raw["name"]), prompt=str(turn_raw["prompt"])))
    seed_raw = raw.get("seed_dir")
    seed_dir = None
    if seed_raw is not None:
        seed_dir = (base_dir / str(seed_raw)).resolve()
        if not seed_dir.is_dir():
            raise ConfigError(f"{where}.seed_dir does not exist: {seed_dir}")
    return Scenario(
        id=str(raw["id"]),
        task=str(raw["task"]),
        clean_spec=str(raw["clean_spec"]),
        error=error,
        turns=tuple(turns),
        seed_dir=seed_dir,
    )


def _sequence(value: Any, where: str) -> Sequence[Any]:
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
        raise ConfigError(f"{where} must be an array")
    return value


def _strings(value: Any, where: str) -> tuple[str, ...]:
    return tuple(str(item) for item in _sequence(value, where))


def _require_keys(raw: Mapping[str, Any], keys: set[str], where: str) -> None:
    missing = sorted(keys.difference(raw))
    if missing:
        raise ConfigError(f"{where} is missing required keys: {', '.join(missing)}")


def _reject_keys(raw: Mapping[str, Any], keys: set[str], where: str) -> None:
    unknown = sorted(set(raw).difference(keys))
    if unknown:
        raise ConfigError(f"{where} has unknown keys: {', '.join(unknown)}")
