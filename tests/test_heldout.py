import heapq
import itertools
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pink_elephant.adapters.base import AdapterRequest
from pink_elephant.adapters.openrouter import OpenRouterChatAdapter
from pink_elephant.heldout import (
    CONDITIONS,
    EXAMPLE_ARTIFACT,
    EXAMPLE_JSON,
    EXAMPLE_PLAIN,
    TWO_CALL,
    final_request,
    initial_request,
    make_suite,
    measure,
    solve,
)
from pink_elephant.study import canonical
from scripts.run_heldout import Echo, run


class HeldoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suite = make_suite()

    def test_deterministic_crossed_disjoint_suite(self):
        self.assertEqual(self.suite, make_suite())
        self.assertEqual(len(self.suite["cases"]), 96)
        tasks = {c["task_id"] for c in self.suite["cases"]}
        self.assertEqual(len(tasks), 48)
        old = json.loads(Path("studies/continuation-pilot.json").read_text())
        self.assertFalse({t["family"] for t in old["tasks"]} & {c["family"] for c in self.suite["cases"]})
        for task in tasks:
            rows = [c for c in self.suite["cases"] if c["task_id"] == task]
            self.assertEqual(len({r["target"] for r in rows}), 2)
            self.assertEqual(rows[0]["gold"], rows[1]["gold"])

    def test_no_gold_in_initial_requests(self):
        for case in self.suite["cases"]:
            for condition in CONDITIONS:
                s, p, h = initial_request(case, condition)
                self.assertNotIn(canonical(case["gold"]), s + p + "".join(m.content for m in h))

    def test_factorial_holds_roles_and_facts_fixed(self):
        case = self.suite["cases"][0]
        for a, b in (("clean_plain", "clean_json"), ("exposed_plain", "exposed_json")):
            s, p, h = initial_request(case, a)
            ss, pp, hh = initial_request(case, b)
            self.assertEqual((s, p), (ss, pp))
            self.assertEqual([m.role for m in h], [m.role for m in hh])
            self.assertEqual(h[:-1], hh[:-1])
            self.assertEqual(h[-1].content, EXAMPLE_PLAIN)
            self.assertEqual(hh[-1].content, EXAMPLE_JSON)
            self.assertIn(EXAMPLE_ARTIFACT, h[-1].content)

    def test_clean_and_rebuild_never_name_target(self):
        case = self.suite["cases"][0]
        for c in ("clean_plain", "clean_json", "reset_json", "spec_rebuild"):
            s, p, h = initial_request(case, c)
            self.assertNotIn(case["target"], s + p + "".join(m.content for m in h))
        self.assertIn(case["target"], initial_request(case, "faithful_summary")[1])

    def test_reconstruction_not_rescued_with_gold_or_original_task(self):
        case = self.suite["cases"][0]
        for c in ("faithful_summary", "spec_rebuild"):
            s, p, h = final_request(case, c, "prepared context")
            text = s + p + "".join(m.content for m in h)
            self.assertIn("prepared context", text)
            self.assertNotIn(case["spec"], text)
            self.assertNotIn(canonical(case["gold"]), text)

    def test_scoring_unknowns_and_format_sensitivity(self):
        c = self.suite["cases"][0]
        text = canonical({"result": c["gold"], "artifact": "Useful checks."})
        self.assertTrue(measure(text, c)["strict_success"])
        fenced = measure("```json\n" + text + "\n```", c)
        self.assertFalse(fenced["strict_success"])
        self.assertTrue(fenced["normalized_success"])
        self.assertIsNone(measure(text + "}", c)["result_correct"])
        self.assertFalse(measure(canonical({"result": {}, "artifact": "x"}), c)["result_correct"])

    def test_independent_oracles(self):
        for c in self.suite["cases"][::2]:
            d, f = c["data"], c["family"]
            if f == "weighted_routes":
                queue = [(0, [d["start"]])]
                while queue:
                    cost, path = heapq.heappop(queue)
                    if path[-1] == d["end"]:
                        expected = {"cost": cost, "path": path}
                        break
                    for a, b, w in d["edges"]:
                        if a == path[-1] and b not in path:
                            heapq.heappush(queue, (cost + w, path + [b]))
            elif f == "precedence_order":
                valid = [p for p in itertools.permutations(d["jobs"])
                         if all(p.index(a) < p.index(b) for a, b in d["before"])]
                expected = {"order": list(min(valid))}
            elif f == "free_intervals":
                merged = []
                for a, b in sorted(d["busy"]):
                    if merged and a <= merged[-1][1]:
                        merged[-1][1] = max(b, merged[-1][1])
                    else:
                        merged.append([a, b])
                gaps, start = [], d["window"][0]
                for a, b in merged + [[d["window"][1], d["window"][1]]]:
                    if a - start >= d["minimum"]:
                        gaps.append([start, a])
                    start = b
                expected = {"intervals": gaps}
            elif f == "ordered_access_rules":
                ids = []
                for record in d["records"]:
                    decision = False
                    for rule in reversed(d["rules"]):
                        if rule["when"].items() <= record.items():
                            decision = rule["allow"]
                    if decision:
                        ids.append(record["id"])
                expected = {"allowed": sorted(ids)}
            elif f == "object_transfers":
                owners = {}
                for obj, who in reversed(d["events"]):
                    if obj not in owners:
                        owners[obj] = d["initial"][obj] if who == "ORIGINAL" else who
                expected = {"owners": {obj: owners.get(obj, who) for obj, who in d["initial"].items()}}
            else:
                names = sorted(d["allowed"])
                candidates = []
                for values in itertools.product(*(d["allowed"][n] for n in names)):
                    x = dict(zip(names, values))
                    if len(set(values)) == 5 and all(x[a] < x[b] for a, b in d["before"]) and all(abs(x[a] - x[b]) > 1 for a, b in d["not_adjacent"]):
                        candidates.append(values)
                expected = {"slots": dict(zip(names, min(candidates)))}
            self.assertEqual(c["gold"], expected, c["task_id"])

    def test_invalid_assignment_and_cycle_rejected(self):
        with self.assertRaises(ValueError):
            solve("precedence_order", {"jobs": ["A", "B"], "before": [["A", "B"], ["B", "A"]]})
        with self.assertRaises(ValueError):
            initial_request(self.suite["cases"][0], "invented")

    def test_runner_isolation_and_stage_counts(self):
        suite = {**self.suite, "cases": self.suite["cases"][:1]}
        with tempfile.TemporaryDirectory() as tmp:
            path = run({"seed": 1, "max_request_text_bytes": 24000}, suite, Echo(), Path(tmp) / "run", Path(tmp) / "STOP", software_test=True)
            events = [json.loads(line) for line in path.read_text().splitlines()]
            self.assertEqual(events[0]["evidence_kind"], "software_test")
            self.assertEqual(events[-1]["attempted_calls"], 11)
            self.assertEqual(events[-1]["completed_episodes"], 8)
            self.assertEqual(len(list((path.parent / "episodes").iterdir())), 8)
            requests = [e for e in events if e["event"] == "heldout_request"]
            self.assertEqual(sum(e["condition"] in TWO_CALL for e in requests), 6)

    def test_failure_stops_all_later_dispatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            adapter = Echo()
            with patch.object(adapter, "run", side_effect=RuntimeError("failed")) as call:
                path = run({"seed": 1, "max_request_text_bytes": 24000}, self.suite, adapter,
                           Path(tmp) / "run", Path(tmp) / "STOP", software_test=True)
                self.assertEqual(call.call_count, 1)
            self.assertTrue((Path(tmp) / "STOP").is_file())
            self.assertEqual(json.loads(path.read_text().splitlines()[-1])["completed_episodes"], 0)

    def test_reasoning_disabled_is_explicit_and_legacy_omits_parameter(self):
        response = {"choices": [{"message": {"content": "ok"}}], "usage": {"cost": 0.001}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            request = AdapterRequest("s", "p", (), root, root, "id", "x", 1)
            for effort in (None, "none"):
                adapter = OpenRouterChatAdapter("vendor/model", api_key="secret", reasoning_effort=effort)
                with patch.object(adapter, "_post", return_value=response) as post:
                    adapter.run(request)
                payload = post.call_args.args[1]
                self.assertEqual(payload.get("reasoning"), None if effort is None else {"effort": "none"})


if __name__ == "__main__":
    unittest.main()
