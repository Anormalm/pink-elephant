# Anonymous supplementary software

This archive accompanies **Separating Lexical Recurrence from Format Failure in Context-Reset Evaluation**. It is an exploratory measurement case study, not a competitive mitigation benchmark.

The frozen held-out extension contains 3,168 calls and 2,304 final answers on 48 base
tasks, two target variants, eight arms and three configurations. Gold answers are not
supplied. All final answers have zero exact target hits, but task/contract outcomes
vary; human semantic relevance and artifact usefulness remain unmeasured. The compared
rebuild and recheck in that authored panel are minimal inspired adaptations.

The external replay adds 48 public LiC math and 24 ICF revision tasks, eight policies
and two configurations. All 3,031 generation calls / 1,152 finals completed. AC3 core
final-turn stages and a complete bounded Self-Refine loop are implemented, but this
is not original-system, official-score or exhaustive SOTA reproduction. GPT judging
stops after 338 valid outputs; DeepSeek returns 384, with 19 unparseable. Missing
and invalid judgments remain unknown. Judges disagree on 94/323 jointly valid items.
See `studies/EXTERNAL.md` for fidelity, scoring and operational limits.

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

All four earlier analysis JSON summaries reproduce byte-for-byte. Unknown content
in unparseable responses is not counted as correct. The pilot's first-turn clean/reset
contexts are identical policy settings, not different treatments. None adds human labels.

External analysis requires initial retrieval of pinned public sources (network, no
inference key or paid call), then runs offline:

```bash
python -m scripts.prepare_external --fetch
python -m scripts.analyze_external \
  results/acl2027-external/generation-openai.events.jsonl.gz \
  results/acl2027-external/generation-deepseek.events.jsonl.gz \
  results/acl2027-external/judge-openai.events.jsonl.gz \
  results/acl2027-external/judge-deepseek.events.jsonl.gz --output reproduced-external
python -m scripts.render_external_tables \
  --summary reproduced-external/summary.json --output external-display-tables
node tests/revision_annotation_viewer.cjs
```

The fifth summary, outcome/cost/contrast tables and public traces reproduce without
rescoring or inference. ICF source files and request text are withheld. The source
hashes enable reconstruction; model outputs can echo source text and are not assigned
a blanket license. Preserve `studies/THIRD_PARTY_NOTICES.md` and review upstream rights.

External blank human packets must be exported **outside this extracted repository**:

```bash
python -m scripts.export_external_annotations --output /local/private/external-packets
```

They contain all 384 ICF outputs for each of two independent raters, adding 768 reviews
to the earlier 1,152. Total outstanding work is 960 outputs per person / 1,920 reviews,
under two distinct rubrics, with zero human labels completed. Keep source-bearing
packets and private mappings local. Do not treat model judgments as human validation.

`studies/acl2027-plan.json` preserves the original three-model design. `studies/acl2027-final-plan.json` records the operational amendment after a provider location restriction. The data archive retains excluded connectivity and interrupted logs separately. Those logs are not primary evidence. Their error strings have provider account IDs redacted; manifests retain original and released hashes.

No credentials are included. Reproduction of analysis does not require an API key. Do not run paid experiments without separate budget authorization and an appropriate key/ledger. The software offers local shared reservations or a server-side capped-key preflight; neither changes provider settings.

The earlier pilot supplies an externally prepared answer; the held-out extension does
not. Reported lexical metrics are not semantic relevance judgments. No human annotation
study, naturalistic repair, executed-code evaluation, or genuine generated-artifact
handoff is represented by these data. The held-out summary's accounting is historical.
Adding external recorded charges gives $6.390764404 known reported charges. The final
external terminal snapshot contains $18.052080808 conservative debit, below the
original $25 total: $12.781528808 settled, $4.214784 old ambiguous ceiling, and
$1.055768 new unknown request. There is no in-flight request; further paid dispatch
is blocked pending reconciliation. These numbers are not a final invoice audit.

Generative tools assisted with implementation, research support, analysis tooling, and drafting. They are not authors; human authors are responsible for verifying the submission.
