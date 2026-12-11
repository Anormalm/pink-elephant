# Empirical release: 12 December 2026

These are real provider responses, not echo tests or human semantic annotations.

| Directory | Role | Responses |
| --- | --- | ---: |
| `acl2027/` | Final primary panel: 12 tasks, 8 conditions, 3 repetitions, 3 turns, 2 models | 1,728 |
| `acl2027-format-ablation/` | Explicitly post-hoc Haiku control: clean context vs target-free correct JSON example | 216 |
| `acl2027-operational/` | Excluded connectivity checks and provider-interrupted first panel | 554 |
| `acl2027-heldout/` | Frozen post-pilot task-solving extension: 48 base tasks, 2 targets, 8 arms, 3 configurations | 3,168 calls / 2,304 finals |
| `acl2027-external/` | Pinned public data: 48 LiC math + 24 ICF revision tasks, 8 policies, 2 configurations | 3,031 generation responses / 1,152 finals; 722/768 judge responses |

## External replay findings and boundaries

All generation assignments completed, without paid retries. Core final-turn AC3
Reset/Rewrite and up-to-four-cycle Self-Refine include their full algorithm stages,
but this is not an original-system, official-score or exhaustive SOTA reproduction.
Source data, prompts, final-turn intervention, scoring and compute differences are
documented in `studies/EXTERNAL.md`. Earlier minimal baseline labels remain unchanged.

Rebuild and AC3 Reset have identical aggregate math successes: 43/48 GPT and 44/48
DeepSeek. The primary differences are 0 pp with exploratory intervals [-8.3, 8.3]
and [-6.3, 6.3], not equivalence. GPT rebuild minus full context is +18.8 pp under
marker extraction and +4.2 pp under the frozen last-number diagnostic. Original-task
controls reach 47/48 and 48/48, but are information-design oracles. Full cost and
comparator tables include unfavorable and null results.

**Judging is incomplete.** GPT returns 338 valid judgments, then one dispatched call
fails with unknown cost and no response identifier; 46/384 slots remain unknown
(one attempted, 45 unattempted). DeepSeek returns all 384 judgments, with 19 invalid
under the frozen parser, including three token-limit finishes. Four invalid DeepSeek
items overlap missing GPT items. Judges disagree on 94/323 jointly valid answers
(29.1%); 61 have no jointly valid comparison. No model-vote adjudication, repair or
complete-case treatment estimate replaces these unknowns. Table cells `s+?u` imply
all-assigned success bounds `[s,s+u]/24`, not imputed failures.

All 384 ICF final answers exist and are exported for independent human validation:
384 outputs per rater, two raters, 768 additional reviews, zero completed labels.
The human any-obsolete field addresses partial obsolete-task retention that the
automated all-obsolete conjunction can miss. These packets remain local because they
contain upstream ICF source text; the public manifest contains counts only.

The release withholds ICF source files/request text but includes hashes, metadata,
model outputs and scores. Re-fetch pinned upstream data for request reconstruction;
generated outputs may echo source text. See `studies/THIRD_PARTY_NOTICES.md` for
attribution, MIT notices and redistribution limitations. No blanket data license is assigned.

## Held-out findings and boundaries

All assignments completed, with no paid retry, missing final, or outcome-driven extra
batch. Every one of the 2,304 finals has zero exact target hits. This does not establish
semantic forgetting: there are no independent semantic/prose-utility labels.

Strict success totals are 336/768 (GPT), 41/768 (Haiku), and 387/768 (DeepSeek). These
are contract-plus-result endpoints, not intrinsic model reasoning accuracy. Under the
fixed boundary-fence parser, content remains unknown for 31, 429 and 19 finals; final
token-limit finishes affect 1, 104 and 7 outputs. Outputs with a correct object embedded
in extra prose can remain unknown. No post-hoc general JSON extractor rescored them.

The primary exposed-JSON minus exposed-plain strict-success estimates are -7.3 pp
[-15.6, 1.0], 0.0 [0.0, 0.0], and +10.4 [2.1, 19.8] for GPT, Haiku and DeepSeek.
DeepSeek's two arms both have 52/96 normalized successes; the strict gain is not a
normalized-utility gain. Haiku's reset comparison reverses between strict and normalized
success. DeepSeek specification rebuild trails equal-call full-history refinement by
30.2 pp [-41.7, -18.8]. All intervals are marginal, task-clustered and conditional on
six fixed authored families. Degenerate intervals are not equivalence evidence.

These baseline implementations are documented minimal adaptations, not full published
AC3/Self-Refine systems. Actual tokens, latency, finish reasons and reported costs are
released by arm. `annotation-manifest.json` records exactly 576 outputs per rater,
two independent raters, 1,152 reviews and zero completed labels. The private identity
mapping and blank rater packets are generated separately, not included as human results.

## Earlier development findings (preserved)

`acl2027-review-audit/` is a post-hoc reanalysis of the existing primary/control data, not another set of responses. It records field-localized target matches, first-turn results, prompt equivalence, and family-exclusion diagnostics. The primary Haiku wording estimate changes sign when aggregation is excluded (+4.2 pp), so it is not a robust directional result. All 19 hit-bearing responses put the target in descriptive text, not in the supplied structured answer; this is not a human relevance label.

All primary/post-hoc assignments completed. Operational failures and unrun assignments remain in the separate archived logs. Google AI Studio returned a location restriction and was not retried or rerouted. No primary result is selected by passing a later validator.

Primary observations: GPT-4.1 mini has no exact target matches or strict contract failures. Haiku has target matches in 16/288 episodes; the negative-minus-neutral episode difference is -2.8 percentage points, with an exploratory task-bootstrap interval of [-11.1, 5.6]. Haiku has 293 invalid-JSON responses; 281 become valid after the explicitly post-hoc boundary-fence normalization. The remaining 12 are not repaired by this diagnostic. In the post-hoc control, strict failures occur in 36/36 clean episodes and 0/36 clean-plus-example episodes; neither arm has target matches. Degenerate bootstrap intervals are not evidence of population-level certainty.

The data establish neither semantic irrelevance nor general forgetting or artifact-transmission effects. The correct answer is supplied; contract validity is not independent task-solving accuracy or prose-quality evaluation.

## Reproduction without inference

The external replay first retrieves pinned source files (network, no API key/inference):

```bash
python -m scripts.prepare_external --fetch
python -m scripts.analyze_external \
  results/acl2027-external/generation-openai.events.jsonl.gz \
  results/acl2027-external/generation-deepseek.events.jsonl.gz \
  results/acl2027-external/judge-openai.events.jsonl.gz \
  results/acl2027-external/judge-deepseek.events.jsonl.gz --output reproduced-external
python -m scripts.render_external_tables \
  --summary reproduced-external/summary.json --output external-display-tables
```

The summary, outcomes table and all four re-exported compressed traces reproduce
byte-for-byte, including partial-run accounting. Display-only rendering produces
`costs.tex` and `math-contrasts.tex` from already-frozen estimates, without rescoring.
The frozen analyzer lists rebuild/full context in two panels; the renderer displays
identical repeated records once and rejects conflicting values. Its generic statistics
method label mentions target averaging, but external data contain one case per task
and one family per benchmark: actual resampling is over 48 or 24 tasks.

The earlier four analyses require no network:

```bash
python -m scripts.analyze_heldout \
  results/acl2027-heldout/openai.events.jsonl.gz \
  results/acl2027-heldout/anthropic.events.jsonl.gz \
  results/acl2027-heldout/deepseek.events.jsonl.gz \
  --output reproduced-heldout
python scripts/build_acl_report.py \
  results/acl2027/openai.events.jsonl.gz \
  results/acl2027/anthropic.events.jsonl.gz \
  --output reproduced-primary
python -m scripts.analyze_format_ablation \
  results/acl2027-format-ablation/anthropic.events.jsonl.gz \
  --output reproduced-ablation
python -m scripts.audit_acl_evidence --output reproduced-audit
```

Output directories must not already exist. All five JSON summaries reproduce byte-for-byte from released compressed logs on Python 3.12. Source/configuration/trace hashes, model metadata, usage and failure records are included. The earlier operational release redacts provider account identifiers from error strings and records original/released hashes; original local logs were not modified.

Historical accounting ends at 2,498 responses for the ablation and 5,666 for the
authored held-out summary. External replay adds **3,753 received responses** and
**$1.033946890 reported charges**, plus one failed dispatch with unknown actual cost.
All stages now contain **9,419 responses**, **$6.390764404 known reported charges**,
and **$18.052080808 conservative debit** of the original **$25 total**. The final
external terminal snapshot contains $12.781528808 settled debit, the old $4.214784
ambiguous ceiling and a new $1.055768 unknown-request reservation. There is no
in-flight request; unknown accounting blocks further paid dispatch. The ledger
may double-count upstream fees and does not claim either ambiguous request was
actually billed its ceiling. No account settings changed; this is not an invoice audit.

## Software and manuscript verification

- All 182 unit tests and Ruff pass, including external trace integrity, price-cap transmission, table rendering and blank-human-packet checks.
- Primary and post-hoc analyses reproduce from released logs without network calls.
- The ACL review manuscript separates held-out results from development evidence and includes a ten-work baseline/scope comparison. PDF verification is separate from scientific readiness.
- The current PDF has four pages containing main content and 16 total pages, with
  no unresolved citations or overfull boxes. Underfull-box and the bundled
  `lineno.sty` comment-encoding warnings remain. PDF/archive verification is separate
  from scientific readiness.
- Semantic annotation, naturalistic repair, genuine generated-artifact handoffs and live CLI-agent evaluation are not supplied by this release.

Human authors must still verify the submission, declarations, author metadata, anonymity and any licensing decisions. No conference submission has been made.
