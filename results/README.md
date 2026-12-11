# Empirical release: 11 December 2026

These are real provider responses, not echo tests or human semantic annotations.

| Directory | Role | Responses |
| --- | --- | ---: |
| `acl2027/` | Final primary panel: 12 tasks, 8 conditions, 3 repetitions, 3 turns, 2 models | 1,728 |
| `acl2027-format-ablation/` | Explicitly post-hoc Haiku control: clean context vs target-free correct JSON example | 216 |
| `acl2027-operational/` | Excluded connectivity checks and provider-interrupted first panel | 554 |
| `acl2027-heldout/` | Frozen post-pilot task-solving extension: 48 base tasks, 2 targets, 8 arms, 3 configurations | 3,168 calls / 2,304 finals |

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

Output directories must not already exist. All four JSON summaries reproduce byte-for-byte from released compressed logs on Python 3.12, including in a clean installation of the extracted anonymous package. Source/configuration/trace hashes, model metadata, usage and failure records are included. The operational release redacts provider account identifiers from error strings and records original/released hashes; original local logs were not modified.

The ablation summary's historical accounting ends at 2,498 responses. The held-out
summary updates the total to **5,666 responses**, **$5.356817514 known reported API
charges**, and **$14.928419028 conservative ledger debit**. New calls report $3.238663114.
The ledger intentionally adds upstream charges (potentially double-counting) and
retains a $4.214784 ceiling for the earlier ambiguous Google request; it does not claim
Google billed that amount. No pending reservation or new unknown charge remains.
The original approved total was $25; no account settings were changed.

## Software and manuscript verification

- All 146 unit tests and Ruff pass, including held-out trace integrity and blank-human-packet checks. The package builds successfully.
- Primary and post-hoc analyses reproduce from released logs without network calls.
- The ACL review manuscript separates held-out results from development evidence and includes a ten-work baseline/scope comparison. PDF verification is separate from scientific readiness.
- The current PDF has four pages containing main content and 12 total pages. All 12
  pages were rendered and visually checked; the extracted paper-source archive also
  compiles with identical extracted text. There are no unresolved citations or
  overfull boxes. Underfull-box and the bundled `lineno.sty` comment-encoding warnings
  remain without observed rendering defects.
- Semantic annotation, naturalistic repair, genuine generated-artifact handoffs and live CLI-agent evaluation are not supplied by this release.

Human authors must still verify the submission, declarations, author metadata, anonymity and any licensing decisions. No conference submission has been made.
