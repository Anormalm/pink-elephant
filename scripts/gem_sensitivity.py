"""Post-hoc fixed-output GEM diagnostics. Run from the repository root; no API."""
import json
import random
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path


def summarize(rows):
    policies = defaultdict(dict)
    changes = Counter()
    for row in rows:
        if row["benchmark"] != "lic_math":
            continue
        m = row["metrics"]
        scores = tuple(int(m[k]) for k in ("answer_marker_correct", "last_number_correct"))
        arm, task = row["condition"], row["case_id"]
        if task in policies[arm] or not row["observed"]:
            raise ValueError("duplicate or missing observation")
        policies[arm][task] = scores
        if scores[0] != scores[1]:
            changes[str((scores, m["answer_marker_present"]))] += 1
    tasks = sorted(policies["full_context"])
    if len(tasks) != 48 or len(policies) != 8 or any(set(p) != set(tasks) for p in policies.values()):
        raise ValueError("expected complete matched panel")
    totals = {arm: tuple(map(sum, zip(*p.values()))) for arm, p in policies.items()}
    order = Counter()
    for a, b in combinations(totals.values(), 2):
        u, v = (a[i] - b[i] for i in (0, 1))
        order["reversed" if u*v < 0 else "tie_changed" if (u == 0) != (v == 0) else "stable"] += 1
    # Marker-minus-last change in rebuild's advantage, preserving all four judgments per task.
    delta = []
    for t in tasks:
        rm, rl = policies["spec_rebuild"][t]
        fm, fl = policies["full_context"][t]
        delta.append((rm-fm) - (rl-fl))
    rng = random.Random(17)
    draws = sorted(sum(rng.choices(delta, k=len(tasks))) for _ in range(10000))
    return {"order_pairs": dict(order), "discordance": dict(changes),
            "interaction_pp": [100*x/len(tasks) for x in
                               (sum(delta), draws[249], draws[9749])]}


if __name__ == "__main__":
    rows = json.loads(Path("results/acl2027-external/summary.json").read_text())["rows"]
    print(json.dumps({m: summarize(r) for m, r in rows.items()}, indent=2))
