# Anonymous supplementary software

This archive accompanies **Separating Lexical Recurrence from Format Failure in Context-Reset Evaluation**. It is an exploratory measurement case study, not a competitive mitigation benchmark.

The frozen held-out extension contains 3,168 calls and 2,304 final answers on 48 base
tasks, two target variants, eight arms and three configurations. Gold answers are not
supplied. All final answers have zero exact target hits, but task/contract outcomes
vary; human semantic relevance and artifact usefulness remain unmeasured. The compared
rebuild and recheck are minimal inspired adaptations, not full AC3/Self-Refine reproductions.

Python 3.10 or newer is required. No runtime dependency is required for the study or analysis.

```bash
python -m pip install -e .
python -m unittest discover -s tests -q
pink-elephant study-validate studies/continuation-pilot.json
```

Extract the separate data archive into the software root so that `results/acl2027/` exists. To reproduce the paper tables without network access or paid inference:

```bash
python -m scripts.analyze_heldout \
  results/acl2027-heldout/openai.events.jsonl.gz \
  results/acl2027-heldout/anthropic.events.jsonl.gz \
  results/acl2027-heldout/deepseek.events.jsonl.gz \
  --output reproduced-heldout
python -m scripts.export_heldout_annotations --output blank-human-packets
node tests/annotation_viewer.cjs
```

The held-out summary and three generated tables reproduce byte-for-byte. Node is
only needed for the optional viewer logic check, not the Python analyses. The packet
contains 576 outputs for each of two independent raters (1,152 item reviews); labels
are empty. See `paper/HUMAN_ANNOTATION.md` for the coordinator's handoff. Do not share
the private model/condition key or aggregate results with raters before independent
labels are final. No training/calibration examples count as human study evidence.

The following commands reproduce the earlier, separately labeled development study:

```bash
python scripts/build_acl_report.py \
  results/acl2027/openai.events.jsonl.gz \
  results/acl2027/anthropic.events.jsonl.gz \
  --output reproduced-results
```

The JSON summary, counts, intervals, and raw response hashes should reproduce. The output directory must not already exist. The stored `analysis_implementation_sha256` describes the analyzing source file; changing that source changes that provenance field.

Reproduce the separately labeled post-hoc experiment with:

```bash
python -m scripts.analyze_format_ablation \
  results/acl2027-format-ablation/anthropic.events.jsonl.gz \
  --output reproduced-ablation
```

The post-hoc boundary-fence sensitivity does not replace strict scores. The primary report's accounting predates the post-hoc batch; `all_runs_accounting` in the ablation report includes every recorded batch and the conservative debit for the ambiguous failed request.

Reproduce the separately labeled reviewer diagnostics (first-turn comparisons, family exclusions, field localization, and serialization/content decomposition):

```bash
python -m scripts.audit_acl_evidence --output reproduced-audit
```

All four analysis JSON summaries (held-out, primary pilot, post-hoc ablation and reviewer audit) reproduce byte-for-byte. Unknown content in unparseable responses is not counted as correct. The pilot's first-turn clean/reset contexts are identical policy settings, not different treatments. None of these offline diagnostics adds semantic labels or a full published-system reproduction.

`studies/acl2027-plan.json` preserves the original three-model design. `studies/acl2027-final-plan.json` records the operational amendment after a provider location restriction. The data archive retains excluded connectivity and interrupted logs separately. Those logs are not primary evidence. Their error strings have provider account IDs redacted; manifests retain original and released hashes.

No credentials are included. Reproduction of analysis does not require an API key. Do not run paid experiments without separate budget authorization and an appropriate key/ledger. The software offers local shared reservations or a server-side capped-key preflight; neither changes provider settings.

The earlier pilot supplies an externally prepared answer; the held-out extension does
not. Reported lexical metrics are not semantic relevance judgments. No human annotation
study, naturalistic repair, executed-code evaluation, or genuine generated-artifact
handoff is represented by these data. The complete all-stage accounting is in the
held-out summary: $5.356817514 known reported charges and $14.928419028 conservative
ledger debit, below the original $25 total authorization.

Generative tools assisted with implementation, research support, analysis tooling, and drafting. They are not authors; human authors are responsible for verifying the submission.
