import gzip
import json
import math
import unittest
from pathlib import Path

from scripts.calibrated_transfer import CAL_CASES, FROZEN, ORIGINAL
from scripts.frontier_transfer import MODELS


class CalibratedTransferTest(unittest.TestCase):
    def test_incomplete_endpoint_is_not_reported_as_confirmed(self):
        summary = json.loads(Path("results/frontier-study-v2/summary.json").read_text())
        self.assertTrue(summary["halted"])
        self.assertEqual(summary["assigned"] - summary["observed"], 25)
        for model in summary["models"].values():
            self.assertIsNone(model["paired_interaction_pp"])
            lower, upper = model["all_assigned_bounds_pp"]
            self.assertLess(lower, 0)
            self.assertGreater(upper, 0)

    def test_no_interrupted_or_earlier_task_reused(self):
        with gzip.open(ORIGINAL, "rt") as f:
            touched = {e["case"] for line in f if (e := json.loads(line))["event"] == "request"}
        ids = set(json.loads(FROZEN.read_text()))
        earlier = {
            c["case_id"]
            for c in json.loads(Path("studies/acl2027-external-plan.json").read_text())["cases"]
        }
        self.assertEqual(len(ids), 44)
        self.assertFalse(ids & (earlier | touched | {r[0] for r in CAL_CASES}))

    def test_caps_follow_calibration_and_shared_cap(self):
        meta = json.loads(FROZEN.with_suffix(".settings.json").read_text())
        with gzip.open("results/frontier-study-v2/calibration.jsonl.gz", "rt") as f:
            events = list(map(json.loads, f))
        self.assertEqual(sum(e["event"] == "final" for e in events), 8)
        self.assertFalse(events[-1]["halted"])
        for model in MODELS:
            caps = []
            for stage, floor in [("prefix", 384), ("spec", 512), ("answer", 768)]:
                rs = [
                    e
                    for e in events
                    if e["event"] == "response"
                    and e["model"] == model
                    and e["stage"].split("-")[0] == stage
                ]
                self.assertTrue(all(e["finish"] == "stop" and e["response"] for e in rs))
                caps.append(
                    max(
                        floor,
                        128
                        * math.ceil(1.75 * max(e["usage"]["completion_tokens"] for e in rs) / 128),
                    )
                )
            self.assertEqual(caps, meta["caps"][model])
        self.assertAlmostEqual(
            events[-1]["ledger"]["charges"]["settled"]["debit_usd"], meta["already_settled"]
        )
        self.assertLess(meta["already_settled"] + meta["max_nominal_usd"] + 0.25, 15)
