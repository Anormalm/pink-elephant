"""Score saved finals directly with the pinned LiC numeric evaluator, not its LM extraction stage."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
from runpy import run_path

from pink_elephant.external import math_score
from scripts.gem_marked_line import focal_panels


def upstream(root):
    root = root.resolve()
    for name, expected in {
        "tasks/math/task_math.py": "84d5ee8e76f7b177d1828fd53dc7d197f4b240a5147536fad6300621f7390525",
        "task_base.py": "c1a97834402eda164d6abb5d1b442c2aaf87ee7d79ae3f147a8d9bfd64ac70de",
    }.items():
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"unexpected upstream source: {name}")
    sys.path.insert(0, str(root))
    try:
        evaluator = run_path(str(root / "tasks/math/task_math.py"))["TaskMath"].evaluator_function
    finally:
        sys.path.pop(0)
    # LiC extracts its reference from the suffix following ####.
    return lambda text, gold: bool(evaluator(None, text, {"answer": "#### " + gold})["score"])


def summarize(score):
    result = {}
    for tag, panel in focal_panels():
        result[tag] = {}
        for arm in ("full_context", "spec_rebuild"):
            pairs = [(score(text, gold), math_score(text, gold)["last_number_correct"])
                     for (_, policy), (text, gold) in panel.items() if policy == arm]
            result[tag][arm] = {"n": len(pairs), "upstream_correct": sum(a for a, b in pairs),
                                "last_correct": sum(b for a, b in pairs),
                                "item_disagreements": sum(a != b for a, b in pairs)}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lic_checkout", type=Path)
    print(json.dumps(summarize(upstream(parser.parse_args().lic_checkout)), indent=2))
