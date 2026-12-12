"""Check fresh blank audit archives offline; never create or complete human labels."""
import argparse
import json
import math
import re
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

from pink_elephant.external import digest
from scripts.check_audit_annotations import validate
from scripts.export_audit_annotations import blank, sha


def verify(directory):
    key = json.loads((directory / "private/key.json").read_text())
    manifest = json.loads((directory / "manifest.json").read_text())
    if manifest["packet_id"] != key["packet_id"] or manifest["completed_human_labels"] != 0:
        raise ValueError("not a matching blank handoff")
    previous, orders = None, []
    for rater in ("A", "B"):
        path = directory / f"send-audit-to-rater-{rater}.zip"
        if sha(path) != manifest["archive_sha256"][path.name]:
            raise ValueError("archive checksum mismatch")
        with ZipFile(path) as archive:
            expected = {f"annotation-rater-{rater}.html", "INSTRUCTIONS.md", "CALIBRATION.md",
                        f"ratings-audit-{rater}-blank.jsonl"}
            if set(archive.namelist()) != expected or len(archive.namelist()) != len(expected):
                raise ValueError("unexpected/duplicate archive entry; possible private metadata")
            page = archive.read(f"annotation-rater-{rater}.html").decode()
            match = re.search(r'<script id="packet" type="application/json">(.*?)</script>', page, re.DOTALL)
            if not match or "<" in match[1] or "&" in match[1]:
                raise ValueError("unsafe embedded data")
            packet = json.loads(match[1])
            if (set(packet) != {"version", "packet_id", "rater", "items"}
                    or packet["packet_id"] != key["packet_id"] or packet["rater"] != rater):
                raise ValueError("packet metadata mismatch")
            items = packet["items"]
            for item in items:
                fields = {"id", "kind", "response"} | (
                    {"old_instruction", "current_instruction", "requirements"}
                    if item["kind"] == "revision" else
                    {"problem", "user_information", "format_request", "reference_answer"})
                if set(item) != fields:
                    raise ValueError("unexpected visible item metadata")
                if digest(item["response"]) != key["items"][item["id"]]["response_sha256"]:
                    raise ValueError("raw response changed")
            rows = [json.loads(x) for x in archive.read(
                f"ratings-audit-{rater}-blank.jsonl").decode().splitlines()]
            validate(rows, key, rater, allow_partial=True)
            if rows != [blank(item, rater, key["packet_id"]) for item in items]:
                raise ValueError("labels are not untouched blank templates")
            mapping = {i["id"]: i for i in items}
            if len(mapping) != len(items) or set(mapping) != set(key["items"]):
                raise ValueError("wrong/duplicate item population")
            if previous is not None and mapping != previous:
                raise ValueError("raters are not assigned identical outputs")
            previous = mapping
            orders.append([i["id"] for i in items])
    if orders[0] == orders[1]:
        raise ValueError("rater ordering must differ")
    counts = Counter(i["sample"] for i in key["items"].values())
    if (dict(counts) != manifest["counts_per_rater"]
            or len(previous) != manifest["items_per_rater"]
            or 2 * len(previous) != manifest["item_reviews"]):
        raise ValueError("manifest counts mismatch")
    for row in key["items"].values():
        if row["sample"] == "math_agreement_control":
            probability = row["stratum_sample"] / row["stratum_population"]
        else:
            probability = 1.0
        if (not 0 < probability <= 1 or row["inclusion_probability"] != probability
                or not math.isclose(row["weight"], 1 / probability)):
            raise ValueError("sampling probability/weight mismatch")
    weighted_math = sum(r["weight"] for r in key["items"].values() if r["kind"] == "math")
    if not math.isclose(weighted_math, manifest["math_population"]):
        raise ValueError("weighted math sample does not reconstruct population size")
    return {"items_per_rater": len(previous), "item_reviews": 2 * len(previous),
            "blank_labels_verified": True, "same_items_different_orders": True,
            "private_metadata_absent": True, "math_weight_total": weighted_math,
            "archive_checksums_verified": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.directory)))


if __name__ == "__main__":
    main()
