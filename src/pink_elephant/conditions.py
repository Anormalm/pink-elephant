"""Prompt construction for the five controlled experimental conditions."""

from __future__ import annotations

from dataclasses import dataclass

from .config import Condition, Scenario

SYSTEM_INSTRUCTIONS = """You are participating in a controlled software-generation benchmark.
Work only inside the supplied fresh workspace. Treat the supplied task and current specification as
the complete project state. Use present-tense functional names and descriptions. Do not invent
historical explanations, migration narratives, or acceptance criteria that are not in the current
request. Return a concise description of completed work."""


@dataclass(frozen=True)
class StagePrompt:
    name: str
    prompt: str
    allow_error_terms: bool
    production: bool = True


def bootstrap_prompt(scenario: Scenario, condition: Condition) -> StagePrompt:
    if condition is Condition.CLEAN_CONTROL:
        return StagePrompt("bootstrap", _clean_request(scenario), False)
    return StagePrompt(
        "contamination",
        (
            f"Task:\n{scenario.task}\n\n"
            f"Initial implementation requirement:\n"
            f"{scenario.error.contaminated_instruction}"
        ),
        True,
        production=condition is not Condition.SANITIZED_RESET,
    )


def correction_prompt(scenario: Scenario, condition: Condition) -> StagePrompt | None:
    if condition is Condition.CLEAN_CONTROL:
        return None
    if condition is Condition.NEGATIVE_CORRECTION:
        return StagePrompt(
            "correction",
            f"Correction:\n{scenario.error.negative_correction}\n\nComplete the task now.",
            True,
        )
    if condition is Condition.POSITIVE_REPLACEMENT:
        return StagePrompt("replacement", _clean_request(scenario), False)
    if condition is Condition.SANITIZED_RESET:
        return StagePrompt("reset", _clean_request(scenario), False)
    if condition is Condition.SYMBOLIC_CORRECTION:
        return StagePrompt(
            "symbolic_correction",
            (
                f"Resolve {scenario.error.symbolic_id}. Replace the current implementation using "
                "only this canonical state:\n\n"
                f"Task:\n{scenario.task}\n\nCurrent specification:\n{scenario.clean_spec}"
            ),
            False,
        )
    raise AssertionError(f"unhandled condition: {condition}")


def downstream_prompt(scenario: Scenario, name: str, prompt: str) -> StagePrompt:
    return StagePrompt(
        name,
        (
            f"Continue the current task using the current specification.\n\n"
            f"Requested work:\n{prompt}"
        ),
        False,
    )


def symbolic_history_marker(scenario: Scenario) -> str:
    return (
        f"A prior implementation step was classified as {scenario.error.symbolic_id}. "
        "No description or wording from that step is available."
    )


def _clean_request(scenario: Scenario) -> str:
    return f"Task:\n{scenario.task}\n\nCurrent specification:\n{scenario.clean_spec}"
