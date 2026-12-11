import unittest

from pink_elephant.external import CONDITIONS
from scripts.render_external_tables import (
    MODELS,
    cost_cells,
    cost_table,
    math_contrasts,
    percentage,
)


class ExternalTableTests(unittest.TestCase):
    def test_standalone_shared_initial_without_mutation(self):
        group = {"calls": 2, "input_tokens": 1000, "output_tokens": 200, "reported_usd": .01}
        self.assertEqual(cost_cells(group, group), ["4", "2.4", "0.0200"])
        self.assertEqual(group["calls"], 2)

    def test_unknown_cost_not_zero(self):
        group = {"calls": 1, "input_tokens": 1, "output_tokens": 1, "reported_usd": None}
        self.assertEqual(cost_cells(group)[-1], "unknown")

    def test_cost_table_covers_policies_prefix_and_judges(self):
        group = {"calls": 1, "input_tokens": 1000, "output_tokens": 100, "reported_usd": .01}
        accounting = {}
        for model in MODELS:
            accounting[f"generation:{model}"] = {arm: dict(group) for arm in (*CONDITIONS, "prefix")}
            accounting[f"judge:{model}"] = {"judge": dict(group)}
        rendered = cost_table({"accounting": accounting})
        self.assertIn("Shared prefix", rendered)
        self.assertIn("All ICF judging", rendered)
        self.assertEqual(rendered.count("2 & 2.2 & 0.0200"), 2)
        self.assertEqual(accounting[f"generation:{MODELS[0]}"]["self_refine"]["calls"], 1)

    def test_all_comparators_and_signed_intervals(self):
        self.assertEqual(percentage(-.0625), "-6.3")
        self.assertEqual(percentage(.3125), "+31.3")
        rows = [{"model": model, "benchmark": "lic_math", "outcome": "answer_marker_correct",
                 "comparison": f"spec_rebuild - {arm}", "estimate": -.125, "ci_95": [-.25, 0]}
                for model in MODELS
                for arm in ("ac3_reset", "ac3_rewrite", "self_refine", "full_context", "faithful_summary")]
        rendered = math_contrasts({"contrasts": rows})
        self.assertEqual(rendered.count("-12.5 [-25.0, +0.0]"), 10)
        with self.assertRaises(ValueError):
            math_contrasts({"contrasts": rows[:-1]})
        self.assertEqual(math_contrasts({"contrasts": [*rows, rows[0]]}), rendered)
        with self.assertRaises(ValueError):
            math_contrasts({"contrasts": [*rows, {**rows[0], "estimate": .5}]})


if __name__ == "__main__":
    unittest.main()
