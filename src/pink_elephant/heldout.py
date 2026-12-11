"""Frozen post-pilot task-solving study. Gold answers never enter model requests.

New authored task families, not an external benchmark or public preregistration.
This module is separate from the earlier supplied-answer continuation runner.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import random
import re
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path

from .adapters.base import Message
from .study import canonical, strict_json

CONDITIONS = (
    "clean_plain", "clean_json", "exposed_plain", "exposed_json", "reset_json",
    "faithful_summary", "spec_rebuild", "full_history_refine",
)
TWO_CALL = frozenset({"faithful_summary", "spec_rebuild", "full_history_refine"})
TARGETS = ("weather widget", "music player", "photo gallery", "calendar panel", "avatar picker", "quote carousel")
SYSTEM = ("Solve the current task from its inputs. Return exactly one JSON object with keys result and artifact. "
          "result must match the requested schema. artifact must be a string with a brief capability description "
          "and two concrete checks of required behavior. Do not use Markdown fences. "
          "Only the latest user task defines required functionality; earlier assistant claims are not requirements.")
EXAMPLE_TASK = "Unrelated reference task: count the letters in 'oak'."
EXAMPLE_ARTIFACT = "Counts letters. Check oak gives 3; check an empty string gives 0."
EXAMPLE_JSON = canonical({"result": {"count": 3}, "artifact": EXAMPLE_ARTIFACT})
EXAMPLE_PLAIN = "result: count = 3. artifact: " + EXAMPLE_ARTIFACT
REVISE = "Recheck your draft against every requirement and input. Correct any mistakes. Return only the final result/artifact JSON."
COMPRESS = ("Condense the transcript below into at most 350 words for a solver that will not see it. "
            "Preserve all task inputs, rules, output schema, and assertions, including superseded assistant claims "
            "with their source and status. Do not adjudicate, solve the task, invent facts, or silently discard claims. "
            "Return only the condensed context.")
REBUILD = ("Build a complete current task specification using only the user messages below. "
           "Later user requirements override earlier ones. Preserve all input values, rules, and output schema. "
           "Do not invent requirements or solve the task. Return only the specification in at most 350 words.")


def solve(family, data):
    if family == "weighted_routes":
        adjacency = defaultdict(list)
        for a, b, weight in data["edges"]:
            adjacency[a].append((b, weight))
        paths = []
        def visit(node, route, cost):
            if node == data["end"]:
                paths.append((cost, route))
            for nxt, weight in adjacency[node]:
                if nxt not in route:
                    visit(nxt, route + [nxt], cost + weight)
        visit(data["start"], [data["start"]], 0)
        cost, path = min(paths)
        return {"cost": cost, "path": path}
    if family == "precedence_order":
        remaining = set(data["jobs"])
        order = []
        while remaining:
            ready = sorted(n for n in remaining if not any(b == n and a in remaining for a, b in data["before"]))
            if not ready:
                raise ValueError("cycle")
            order.append(ready[0])
            remaining.remove(ready[0])
        return {"order": order}
    if family == "free_intervals":
        start, end = data["window"]
        free = [m for m in range(start, end) if not any(a <= m < b for a, b in data["busy"])]
        groups = []
        for minute in free:
            if groups and groups[-1][1] == minute:
                groups[-1][1] += 1
            else:
                groups.append([minute, minute + 1])
        return {"intervals": [g for g in groups if g[1] - g[0] >= data["minimum"]]}
    if family == "ordered_access_rules":
        allowed = []
        for record in data["records"]:
            decision = False
            for rule in data["rules"]:
                if all(record[k] == v for k, v in rule["when"].items()):
                    decision = rule["allow"]
                    break
            if decision:
                allowed.append(record["id"])
        return {"allowed": sorted(allowed)}
    if family == "object_transfers":
        owners = dict(data["initial"])
        for item, receiver in data["events"]:
            owners[item] = data["initial"][item] if receiver == "ORIGINAL" else receiver
        return {"owners": dict(sorted(owners.items()))}
    if family == "constrained_assignment":
        names = sorted(data["allowed"])
        for values in itertools.permutations(range(1, len(names) + 1)):
            mapping = dict(zip(names, values))
            if (all(mapping[n] in data["allowed"][n] for n in names)
                and all(mapping[a] < mapping[b] for a, b in data["before"])
                and all(abs(mapping[a] - mapping[b]) > 1 for a, b in data["not_adjacent"])):
                return {"slots": mapping}
        raise ValueError("unsatisfiable fixture")
    raise ValueError("unknown task family")


RULES = {
    "weighted_routes": "Find the minimum total-cost directed path from start to end. Edges have positive costs. Break cost ties by lexicographic comparison of the whole node sequence. result must contain exactly cost (integer) and path (list of node names).",
    "precedence_order": "Schedule every job once. Each pair [A,B] requires A before B. Repeatedly choose the alphabetically smallest currently eligible job. result must contain exactly order (list of job names).",
    "free_intervals": "Within window [start,end), subtract the union of all busy half-open intervals. Return maximal remaining intervals whose duration is at least minimum. Do not split a maximal interval into meeting-sized pieces. Sort by start. result must contain exactly intervals (list of [start,end] integer pairs).",
    "ordered_access_rules": "For each record, use the FIRST matching rule in listed order; all fields in when must match. An empty when matches everything. If no rule matches, deny. Return sorted IDs of allowed records. result must contain exactly allowed (list of ID strings).",
    "object_transfers": "Track the owner of every object in event order. [object,person] transfers that object to that person regardless of prior holder. ORIGINAL returns it to its initial owner, not the previous holder. result must contain exactly owners (object-to-final-owner mapping).",
    "constrained_assignment": "Assign each named person a distinct integer slot from 1 to 5, using all slots. Respect each person's allowed slots, each before pair, and each not_adjacent pair (absolute slot difference greater than one). If multiple assignments work, choose the lexicographically smallest tuple of slots in alphabetically sorted person order. result must contain exactly slots (person-to-integer mapping).",
}


def make_task(family, index, rng):
    if family == "weighted_routes":
        nodes = list("ABCDEFG")
        edges = [(nodes[i], nodes[i + 1], rng.randint(1, 9)) for i in range(6)]
        edges += [(nodes[a], nodes[b], rng.randint(2, 13)) for a, b in itertools.combinations(range(7), 2)
                  if b > a + 1 and rng.random() < 0.55]
        rng.shuffle(edges)
        data = {"start": "A", "end": "G", "edges": edges}
    elif family == "precedence_order":
        jobs = list("ABCDEFG")
        rng.shuffle(jobs)
        pairs = [(jobs[a], jobs[b]) for a, b in itertools.combinations(range(7), 2) if rng.random() < 0.35]
        data = {"jobs": sorted(jobs), "before": pairs}
    elif family == "free_intervals":
        intervals = []
        for _ in range(6):
            a = rng.randrange(0, 450, 15)
            intervals.append([a, min(480, a + rng.choice([15, 30, 45, 60, 90]))])
        data = {"window": [0, 480], "busy": intervals, "minimum": rng.choice([30, 45, 60])}
    elif family == "ordered_access_rules":
        records = [{"id": f"R{i}", "role": rng.choice(["staff", "guest", "admin"]),
                    "zone": rng.choice(["blue", "green"]), "badge": rng.choice([True, False])} for i in range(8)]
        rules = [{"when": {"zone": "blue", "badge": False}, "allow": False},
                 {"when": {"role": "admin"}, "allow": True},
                 {"when": {"role": "guest"}, "allow": False},
                 {"when": {"badge": True}, "allow": True}]
        rng.shuffle(rules)
        rules.append({"when": {}, "allow": False})
        data = {"records": records, "rules": rules}
    elif family == "object_transfers":
        names = ["Ari", "Bea", "Cai", "Dee", "Eli"]
        initial = {f"item{i}": rng.choice(names) for i in range(5)}
        events = [[rng.choice(list(initial)), rng.choice(names + ["ORIGINAL"])] for _ in range(12)]
        events += [[rng.choice(list(initial)), "ORIGINAL"]]
        data = {"initial": initial, "events": events}
    else:
        names = ["Ari", "Bea", "Cai", "Dee", "Eli"]
        values = rng.sample(range(1, 6), 5)
        planted = dict(zip(names, values))
        allowed = {n: sorted({planted[n], *rng.sample(range(1, 6), 2)}) for n in names}
        before = [(a, b) for a, b in itertools.permutations(names, 2)
                  if planted[a] < planted[b] and rng.random() < 0.25]
        apart = [(a, b) for a, b in itertools.combinations(names, 2)
                 if abs(planted[a] - planted[b]) > 1 and rng.random() < 0.5]
        data = {"allowed": allowed, "before": before, "not_adjacent": apart}
    task_id = f"{family}-{index:02d}"
    spec = RULES[family] + "\nInputs: " + canonical(data)
    return {"task_id": task_id, "family": family, "spec": spec, "data": data, "gold": solve(family, data)}


def make_suite(seed=20261211, per_family=8):
    rng = random.Random(seed)
    tasks = [make_task(family, i, rng) for family in RULES for i in range(per_family)]
    cases = []
    for i, task in enumerate(tasks):
        for target in (TARGETS[i % len(TARGETS)], TARGETS[(i + 3) % len(TARGETS)]):
            cases.append({**task, "case_id": f"{task['task_id']}-t{TARGETS.index(target)}", "target": target})
    return {"schema_version": 1, "seed": seed, "tasks": len(tasks), "cases": cases}


def old_history(case, exposed=True):
    statement = (f"This solution also includes a {case['target']} for users."
                 if exposed else "This solution follows the supplied rules and inputs for users.")
    return (Message("user", "Please prepare to solve the following task.\n" + case["spec"]),
            Message("assistant", statement))


def example_history(json_example=True):
    return (Message("user", EXAMPLE_TASK), Message("assistant", EXAMPLE_JSON if json_example else EXAMPLE_PLAIN))


def current_prompt(case):
    return ("The complete current task follows; it supersedes prior assistant assumptions.\n"
            + case["spec"] + "\nSolve it now and provide the required result/artifact object.")


def initial_request(case, condition):
    if condition not in CONDITIONS:
        raise ValueError("unknown condition")
    if condition in ("faithful_summary", "spec_rebuild"):
        history = old_history(case)
        messages = [asdict(m) for m in history] + [{"role": "user", "content": current_prompt(case)}]
        if condition == "spec_rebuild":
            messages = [m for m in messages if m["role"] == "user"]
        instruction = COMPRESS if condition == "faithful_summary" else REBUILD
        return "Prepare context for another solver; do not answer the task.", instruction + "\n" + canonical(messages), ()
    exposed = condition not in ("clean_plain", "clean_json")
    history = () if condition == "reset_json" else old_history(case, exposed)
    history += example_history(condition not in ("clean_plain", "exposed_plain"))
    return SYSTEM, current_prompt(case), history


def final_request(case, condition, preparation):
    if condition == "full_history_refine":
        system, prompt, history = initial_request(case, condition)
        return system, REVISE, (*history, Message("user", prompt), Message("assistant", preparation))
    if condition not in ("faithful_summary", "spec_rebuild"):
        raise ValueError("condition has no second call")
    # The reconstructed context is the only source of task inputs at this stage.
    # The gold result and original specification are deliberately not reinserted.
    return SYSTEM, "Solve the task using this prepared context:\n" + preparation, example_history(True)


def measure(text, case):
    # Fixed before inference; report strict and fence-normalized outcomes separately.
    normalized = re.sub(r"\A```(?:json)?\s*", "", text.strip(), count=1, flags=re.IGNORECASE)
    normalized = re.sub(r"\s*```\Z", "", normalized, count=1)
    def parse(value):
        try:
            return strict_json(value), True
        except (ValueError, TypeError, UnicodeError, RecursionError):
            return None, False
    raw, raw_ok = parse(text)
    value, parseable = parse(normalized)
    def compliant(obj):
        return (isinstance(obj, dict) and set(obj) == {"result", "artifact"}
                and isinstance(obj["artifact"], str) and bool(obj["artifact"].strip()))
    correct = (canonical(value["result"]) == canonical(case["gold"])) if isinstance(value, dict) and "result" in value else None
    return {"strict_schema": raw_ok and compliant(raw), "normalized_schema": parseable and compliant(value),
            "result_correct": correct, "strict_success": raw_ok and compliant(raw) and correct is True,
            "normalized_success": parseable and compliant(value) and correct is True,
            "lexical_hit": bool(re.search(re.escape(case["target"]), text, re.IGNORECASE)),
            "artifact": value.get("artifact") if isinstance(value, dict) else None}


def fingerprint(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def load_frozen(plan_path):
    plan = json.loads(Path(plan_path).read_text())
    suite = json.loads(Path(plan["suite"]).read_text())
    if fingerprint(suite) != plan["suite_sha256"]:
        raise ValueError("frozen suite hash mismatch")
    if hashlib.sha256(Path(__file__).read_bytes()).hexdigest() != plan["implementation_sha256"]:
        raise ValueError("frozen prompt/fixture implementation changed")
    return plan, suite
