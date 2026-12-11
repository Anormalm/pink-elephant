"""One-time offline generation and freeze; refuses to replace existing plans."""
import hashlib
import json
from pathlib import Path

from pink_elephant import heldout
from pink_elephant.budget import BudgetLedger


def main():
    suite = heldout.make_suite()
    root = Path("studies")
    suite_path = root / "heldout-solving-v1.json"
    plan_path = root / "acl2027-heldout-plan.json"
    if suite_path.exists() or plan_path.exists():
        raise FileExistsError("never overwrite a frozen study")
    ledger = BudgetLedger("runs/acl2027-pilot-budget.sqlite", 25).snapshot()
    plan = {
        "study": "post-pilot held-out task solving and matched context comparisons",
        "frozen_on": "2026-12-11", "seed": 20261211,
        "status": "new authored families/instances; frozen before their model outputs; not an external benchmark or public preregistration",
        "suite": str(suite_path), "suite_sha256": heldout.fingerprint(suite),
        "implementation_sha256": hashlib.sha256(Path(heldout.__file__).read_bytes()).hexdigest(),
        "runner_sha256": hashlib.sha256(Path("scripts/run_heldout.py").read_bytes()).hexdigest(),
        "base_tasks": 48, "target_variants_per_task": 2, "cases": 96,
        "conditions": list(heldout.CONDITIONS), "temperature": 0.2, "max_output_tokens": 768,
        "max_request_text_bytes": 24000,
        "models": [
            {"tag": "openai", "model": "openai/gpt-4.1-mini", "provider": "openai"},
            {"tag": "anthropic", "model": "anthropic/claude-haiku-4.5", "provider": "anthropic"},
            {"tag": "deepseek", "model": "deepseek/deepseek-v4-flash", "provider": "deepinfra/fp8", "reasoning_effort": "none"},
        ],
        "planned_calls_per_model": 1056, "planned_final_answers_per_model": 768,
        "budget_ledger": "runs/acl2027-pilot-budget.sqlite", "total_cap_usd_all_stages": 25,
        "ledger_before_heldout": ledger,
        "budget_policy": "same original ledger, enforced routing price caps, doubled full-context reservations; local pre-dispatch contention may wait up to 130 seconds; stop all models on first external failure or exhausted available budget; no paid retries or route fallback",
        "maximum_calls_all_models": 3168,
        "planning_estimate": "At 1200 input and 300 output tokens/call, catalog rates imply about $4.04 reported/$8.08 doubled debit, before cache discounts; not a spending guarantee. Actual dispatch remains gated by full-context reservations.",
        "primary_contrast": ["exposed_json", "exposed_plain", "strict_success"],
        "secondary_contrasts": [
            ["exposed_json", "clean_json", "lexical_hit"],
            ["exposed_json", "clean_json", "strict_success"],
            ["reset_json", "exposed_json", "strict_success"],
            ["spec_rebuild", "faithful_summary", "strict_success"],
            ["spec_rebuild", "full_history_refine", "strict_success"],
        ],
        "factorial": "contamination crossed with plain/JSON encoding of identical unrelated-example facts and identical message roles; no current gold answer is supplied",
        "baseline_matching": "summary, reconstruction, and full-history refinement each use two calls with identical 768-token caps; actual tokens/costs can differ and must be reported; one-call reset/full-context comparisons kept separate",
        "method_attribution": "user-only reconstruction is AC3-inspired; refinement is Self-Refine-inspired. These are documented minimal adaptations, not full-system reproductions or SOTA claims.",
        "statistics": "average two targets within each base task; paired 10000-draw bootstrap resampling 8 base tasks within each of 6 fixed families, seed17; report family-wise and leave-family-out estimates; exploratory marginal intervals, no population equivalence or multiple-comparison significance claims",
        "failure_analysis": "all assigned denominators; missing finals remain unknown with identification bounds, no complete-case wins; normalized parsing is pre-specified boundary-fence removal only",
        "semantic_analysis": "no automated relevance labels; two independent human raters needed",
        "annotation_sampling": "before inference select 2 base tasks per family with seed 271828, include both targets and all 8 conditions/models: 576 final-output slots; all additional lexical-hit finals form a separate diagnostic census, not pooled unweighted into prevalence",
        "stopping": "one fixed panel; no outcome inspection until terminal logs; no additional hypothesis-driven expansion within this run",
    }
    suite_path.write_text(json.dumps(suite, indent=2) + "\n")
    plan_path.write_text(json.dumps(plan, indent=2) + "\n")
    print(json.dumps({"plan": str(plan_path), "suite_sha256": plan["suite_sha256"],
                      "cases": len(suite["cases"]), "calls": 3168}))


if __name__ == "__main__":
    main()
