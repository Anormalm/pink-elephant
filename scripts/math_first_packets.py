"""Create private math-first copies of verified packets; preserve labels and IDs."""
import argparse
import json
import re
from pathlib import Path
from zipfile import ZipFile

from scripts.export_audit_annotations import outside_repository, write_zip
from scripts.export_heldout_annotations import safe_json
from scripts.verify_audit_packets import verify


def export(source, destination):
    verify(source)
    dest = outside_repository(destination)
    dest.mkdir(mode=0o700, parents=True, exist_ok=False)
    for rater in "AB":
        with ZipFile(source / f"send-audit-to-rater-{rater}.zip") as archive:
            files = {name: archive.read(name).decode() for name in archive.namelist()}
        page = f"annotation-rater-{rater}.html"
        match = re.search(r'<script id="packet" type="application/json">(.*?)</script>',
                          files[page], re.DOTALL)
        packet = json.loads(match[1])
        packet["items"].sort(key=lambda x: x["kind"] != "math")
        assert sum(x["kind"] == "math" for x in packet["items"]) == 88
        files[page] = files[page][:match.start(1)] + safe_json(packet) + files[page][match.end(1):]
        blank = f"ratings-audit-{rater}-blank.jsonl"
        rows = {json.loads(line)["id"]: line for line in files[blank].splitlines()}
        files[blank] = "".join(rows[item["id"]] + "\n" for item in packet["items"])
        files["START-HERE.txt"] = (
            "For a fresh assignment: use only this copy. Read INSTRUCTIONS.md and complete "
            "calibration first. Items 1-88 are math, in your assigned order. After item 88, "
            "export a private JSONL checkpoint; retain all 472 rows. The other 384 items "
            "remain pending. This checkpoint is not a final file. Do not discuss study "
            "labels between blocks. Only return a final attested file after all 472 items.\n")
        write_zip(dest / f"math-first-{rater}.zip", files)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    export(args.source, args.destination)
