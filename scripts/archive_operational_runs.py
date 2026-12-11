"""Retain excluded connectivity/interrupted traces with account IDs redacted.

Original ignored logs are never changed. Public manifests record both hashes and
the exact redaction policy. This is operational provenance, not primary evidence.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
from pathlib import Path


def public_trace(raw: bytes) -> tuple[bytes, int]:
    events = [json.loads(line) for line in raw.decode().splitlines() if line.strip()]
    redacted = 0
    for event in events:
        if isinstance(event.get("error"), str):
            event["error"], count = re.subn(r"user_[A-Za-z0-9]{8,}", "[account-id-redacted]", event["error"])
            redacted += count
    output = ("\n".join(json.dumps(e, sort_keys=True, ensure_ascii=True) for e in events) + "\n").encode()
    if b"sk-or-v1-" in output or b"/Users/" in output:
        raise ValueError("credential or local path in archive; audit required")
    return output, redacted


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs-root", type=Path, default=Path("runs"))
    parser.add_argument("--output", type=Path, default=Path("results/acl2027-operational"))
    args = parser.parse_args()
    paths = sorted([*args.runs_root.glob("acl2027-smoke-*/*/events.jsonl"),
                    *args.runs_root.glob("acl2027-panel-*/*/events.jsonl")])
    if len(paths) != 6:
        raise ValueError("expected exactly three smoke and three interrupted model logs")
    args.output.mkdir(parents=True, exist_ok=False)
    manifest = []
    for path in paths:
        original = path.read_bytes()
        public, redacted = public_trace(original)
        events = [json.loads(line) for line in public.decode().splitlines()]
        end = next(e for e in reversed(events) if e["event"] == "study_completed")
        name = path.parts[-3] + ".jsonl.gz"
        (args.output / name).write_bytes(gzip.compress(public, mtime=0))
        manifest.append({
            "file": name, "role": "connectivity" if "smoke" in name else "interrupted_panel",
            "excluded_from_primary_estimates": True,
            "original_sha256": hashlib.sha256(original).hexdigest(),
            "public_sha256": hashlib.sha256(public).hexdigest(),
            "account_id_occurrences_redacted": redacted,
            "calls_attempted": end["calls_attempted"],
            "responses": sum(e["event"] == "study_turn" for e in events),
            "reported_cost_usd": end["reported_cost_usd"], "stop_reason": end["stop_reason"],
        })
    (args.output / "manifest.json").write_text(json.dumps({
        "runs": manifest,
        "redaction": "provider account IDs removed from error strings; JSON reserialized; original private logs unchanged",
        "interpretation": "operational evidence only, excluded from the final-panel estimates",
    }, indent=2) + "\n")
    print(json.dumps({"output": str(args.output), "logs": len(manifest), "responses": sum(r["responses"] for r in manifest)}))


if __name__ == "__main__":
    main()
