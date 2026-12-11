"""Operational handoff: wait for frozen generators, run judges once, then analyze.

Never restarts a paid process. Reads only terminal/progress metadata before all four
runs end. The frozen runner validates its own scientific configuration and ledger.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path


def terminal(path):
    if not path.exists():
        return None
    with path.open("rb") as handle:
        handle.seek(0, 2)
        size = handle.tell()
        handle.seek(max(0, size - 16384))
        lines = handle.read().splitlines()
    try:
        last = json.loads(lines[-1])
    except (ValueError, IndexError):
        return None
    return last if last.get("event") == "external_completed" else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generations", type=Path, nargs=2, required=True)
    parser.add_argument("--api-key-file", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, default=Path("runs/acl2027-external"))
    parser.add_argument("--analysis-output", type=Path, required=True)
    args = parser.parse_args()
    if list(args.output_root.glob("judge-*/events.jsonl")) or args.analysis_output.exists():
        raise ValueError("judge or analysis already exists; no duplicate automatic dispatch")
    marker = args.output_root / "judge-handoff-started.json"
    with marker.open("x") as handle:
        json.dump({"generation_paths": [str(p) for p in args.generations]}, handle)
    print("Waiting for both frozen generation logs to terminate; no outcomes inspected.", flush=True)
    while not all(terminal(p) is not None for p in args.generations):
        if (args.output_root / "STOP.json").exists():
            raise RuntimeError("shared stop marker; judges not started")
        time.sleep(5)
    if any(terminal(p)["stop_reason"] is not None for p in args.generations):
        raise RuntimeError("generation incomplete; judges not started")
    print("Both generation panels terminal. Starting exactly the two frozen judge panels.", flush=True)
    children = []
    for tag in ("openai", "deepseek"):
        children.append(subprocess.Popen([
            sys.executable, "-m", "scripts.run_external", "--model-tag", tag,
            "--api-key-file", str(args.api_key_file), "--output-root", str(args.output_root),
            "--judge-generations", *map(str, args.generations),
        ]))
    statuses = [child.wait() for child in children]
    judges = sorted(args.output_root.glob("judge-*/events.jsonl"))
    if any(statuses) or len(judges) != 2 or not all(terminal(p) is not None for p in judges):
        raise RuntimeError("judge execution did not produce two terminal logs")
    print("Both judge panels terminal. Running frozen offline analysis.", flush=True)
    subprocess.run([sys.executable, "-m", "scripts.analyze_external",
                    *map(str, args.generations), *map(str, judges),
                    "--output", str(args.analysis_output)], check=True)


if __name__ == "__main__":
    main()
