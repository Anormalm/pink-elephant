# Anonymous supplementary software

This archive accompanies **Separating Lexical Recurrence from Format Failure in Context-Reset Evaluation**. It is an exploratory measurement case study, not a competitive mitigation benchmark.

Python 3.10 or newer is required. No runtime dependency is required for the study or analysis.

```bash
python -m pip install -e .
python -m unittest discover -s tests -q
pink-elephant study-validate studies/continuation-pilot.json
```

Extract the separate data archive into the software root so that `results/acl2027/` exists. To reproduce the paper tables without network access or paid inference:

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

All three analysis JSON summaries reproduce byte-for-byte. Unknown content in unparseable responses is not counted as correct. First-turn clean/reset contexts are identical policy settings, not different treatments. None of these offline diagnostics adds semantic labels or evidence against an external baseline.

`studies/acl2027-plan.json` preserves the original three-model design. `studies/acl2027-final-plan.json` records the operational amendment after a provider location restriction. The data archive retains excluded connectivity and interrupted logs separately. Those logs are not primary evidence. Their error strings have provider account IDs redacted; manifests retain original and released hashes.

No credentials are included. Reproduction of analysis does not require an API key. Do not run paid experiments without separate budget authorization and an appropriate key/ledger. The software offers local shared reservations or a server-side capped-key preflight; neither changes provider settings.

The supplied answer is an externally prepared checkpoint. Reported lexical metrics are not semantic relevance judgments. No human annotation study, naturalistic repair, executed-code evaluation, or genuine generated-artifact handoff is represented by this data.

Generative tools assisted with implementation, research support, analysis tooling, and drafting. They are not authors; human authors are responsible for verifying the submission.
