"""Render already-frozen external estimates and accounting; no inference or rescoring."""
import argparse
import json
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from pink_elephant.external import CONDITIONS
from scripts.analyze_external import LABELS

MODELS = ("openai/gpt-4.1-mini", "deepseek/deepseek-v4-flash")


def percentage(value):
    return f"{(Decimal(str(value)) * 100).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP):+.1f}"


def cost_cells(group, initial=None):
    """Standalone refinement includes its shared initial, without changing ledger sums."""
    rows = [group] if initial is None else [group, initial]
    calls = sum(row["calls"] for row in rows)
    tokens = sum(row["input_tokens"] + row["output_tokens"] for row in rows)
    costs = [row["reported_usd"] for row in rows]
    dollars = "unknown" if any(c is None for c in costs) else f"{sum(costs):.4f}"
    return [str(calls), f"{tokens / 1000:.1f}", dollars]


def cost_table(summary):
    lines = [r"\begin{tabular}{@{}lrrrrrr@{}}", r"\toprule",
             r"& \multicolumn{3}{c}{GPT-4.1 mini} & \multicolumn{3}{c}{DeepSeek V4 Flash} \\",
             r"Policy & Calls & Tokens (k) & USD & Calls & Tokens (k) & USD \\", r"\midrule"]
    for arm in (*CONDITIONS, "prefix", "judge"):
        cells = []
        for model in MODELS:
            mode = "judge" if arm == "judge" else "generation"
            groups = summary["accounting"][f"{mode}:{model}"]
            initial = groups["full_context"] if arm == "self_refine" else None
            cells.extend(cost_cells(groups[arm], initial))
        label = LABELS.get(arm, {"prefix": "Shared prefix", "judge": "All ICF judging"}.get(arm))
        if arm == "self_refine":
            label += r"$^{\dagger}$"
        lines.append(label + " & " + " & ".join(cells) + r" \\")
    return "\n".join([*lines, r"\bottomrule", r"\end{tabular}"]) + "\n"


def math_contrasts(summary):
    """Display every pre-specified rebuild comparator, not only favorable estimates."""
    lines = [r"\begin{tabular}{@{}lrr@{}}", r"\toprule",
             r"Rebuild minus & GPT (pp, 95\% CI) & DS (pp, 95\% CI) \\", r"\midrule"]
    for arm in ("ac3_reset", "ac3_rewrite", "self_refine", "full_context", "faithful_summary"):
        cells = []
        for model in MODELS:
            matches = [c for c in summary["contrasts"] if c["model"] == model
                       and c["benchmark"] == "lic_math"
                       and c["outcome"] == "answer_marker_correct"
                       and c["comparison"] == f"spec_rebuild - {arm}"]
            # The frozen analyzer lists rebuild/full both in the rebuild panel
            # and in all-arms/full. Identical repeated records are one estimate.
            if not matches or any(row != matches[0] for row in matches[1:]):
                raise ValueError("missing or conflicting frozen contrast")
            row = matches[0]
            if row["estimate"] is None or row["ci_95"] is None:
                cells.append("unknown")
            else:
                lo, hi = row["ci_95"]
                cells.append(f"{percentage(row['estimate'])} [{percentage(lo)}, {percentage(hi)}]")
        lines.append(LABELS[arm] + " & " + " & ".join(cells) + r" \\")
    return "\n".join([*lines, r"\bottomrule", r"\end{tabular}"]) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", type=Path, default=Path("results/acl2027-external/summary.json"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    summary = json.loads(args.summary.read_text())
    costs, contrasts = cost_table(summary), math_contrasts(summary)
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "costs.tex").write_text(costs)
    (args.output / "math-contrasts.tex").write_text(contrasts)
    print(f"Rendered frozen accounting and contrasts in {args.output}")


if __name__ == "__main__":
    main()
