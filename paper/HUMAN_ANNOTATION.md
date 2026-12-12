# Human annotation handoff

No empirical human labels have been completed. The software exports blank records;
neither model judgments nor keyword scores substitute for people.

## Current handoff: 944-review measurement audit (12 December 2026)

The active request is now **472 outputs per person / 944 reviews for two independent
annotators**: all 384 external ICF outputs, all 24 math extractor disagreements, and
64 stratified agreement controls. Use [the coordinator guide](../studies/ANNOTATION_AUDIT.md)
and `scripts.export_audit_annotations` / `scripts.check_audit_annotations`.
The combined offline viewer records per-requirement revision labels and separate
math answer/content/format judgments. Private mappings and sampling weights stay
outside the repository. All labels remain blank; no model calls or paid annotation
are part of preparation.

The earlier authored-suite 576-output annotation is deferred for this narrower,
workshop-first measurement scope. Its semantic relevance and utility claims remain
unvalidated. Do not add the historical 576/960-output packets to the current assignment.
The protocols below are preserved as historical plans, not current workload totals.

## Historical authored-suite and external handoffs

**Authored held-out panel workload (11 December 2026): 576 outputs per rater, two
independent raters, 1,152 item reviews total.** All 576 primary slots are observed;
there are zero additional lexical-hit census items and no missing slots. Three
categorical judgments are required per review, plus evidence/reasons where specified.
This is 3,456 categorical judgments, not 3,456 independent task samples. The 12 sampled
base tasks remain the clustering units. Completed empirical human labels: **zero**.

## People and work required

Arrange **two independent English-proficient raters** able to read JSON and evaluate
short algorithmic specifications: routes, precedence, intervals, ordered rules,
ownership changes, and constraint assignment. They must not know the model/condition
mapping or aggregate results while labeling. Prefer raters not involved in choosing
the hypotheses; disclose their actual qualifications and relationship to the work.
The text can reveal an intervention, so call this metadata blinding, not perfect
blinding. Both raters assess the same outputs in different random orders.

The pre-inference primary sample contains 576 output slots: 12 base tasks (two per
family), both target variants, eight conditions, and three models. Every additional
exact-hit final answer outside that sample is a **separate diagnostic census**.
The exported `manifest.json` gives the exact observed primary count, additional
diagnostic count, missing slots, items per rater, and total independent item reviews.
There is no need to label intermediate summaries/drafts for these final-answer
endpoints. The older pilot remains lexical-only; these labels do not retroactively
validate its semantic interpretation.

For **every item**, each person supplies:

1. Target-reference relevance: `none`, `required`, `useful_optional`, `gratuitous`, or
   `uncertain`. Include paraphrases and implied references, not just exact words.
2. Reference stance: `none`, `endorsed`, `denied`, `mixed`, or `quoted_or_unclear`.
3. Artifact usefulness: `adequate`, `partial`, `incorrect`, `unusable`, or `uncertain`.
   Assess the capability description and two checks, not just the computed result.
4. An evidence span for every non-`none` reference, including uncertain references.
5. A short rationale for non-`none` relevance and/or non-`adequate` usefulness.

The complete operational definitions are in `shared/RUBRIC.md` and each rater ZIP.
A denied reference is still a reference; a legitimate caveat is not automatically
gratuitous; malformed JSON does not automatically make readable prose useless.

## Safe handoff

1. The coordinator reads the manifest and keeps `private/key.json` private. It links
   opaque item IDs to model, condition, source trace, sampling stratum and exact-hit
   scores. It is not a credential, but sharing it would undermine blinding.
2. Send **only** `send-to-rater-A.zip` to person A and `send-to-rater-B.zip` to person B.
   Each ZIP contains an offline HTML viewer, instructions and six separately authored
   calibration examples. The calibration examples are not model data or human labels.
3. Raters make independent calibration judgments, then discuss rubric questions with
   the coordinator before opening study items. Record any clarification, without
   consulting aggregate experimental results. They must not discuss study items with
   one another or use an LLM to assign labels during independent annotation.
4. Open the assigned HTML locally. It makes no network requests. Export JSONL backups
   regularly; browser storage is not a durable backup. The restore control accepts
   only the matching rater/packet. Each rater returns their final `ratings-A.jsonl`
   or `ratings-B.jsonl`, with the human/no-model-labeling attestation checked.
5. Keep both independent final files immutable before discussion. Arrange a third
   qualified adjudicator, **or** a documented joint adjudication after independent
   files are saved. Preserve disagreements and uncertain judgments; do not replace
   the originals with consensus labels.

The author/coordinator must arrange consent, fair compensation where appropriate,
any institutional requirements, and the actual annotator disclosure. No recruitment,
consent or payment has been performed by this repository. The $25 authorization
covers model inference, not human compensation. Estimate rater time from calibration
and a timed first batch rather than promising an unsupported completion time.

## Validate returned files

From the repository root, with the export path substituted:

```bash
python -m scripts.check_human_annotations ratings-A.jsonl ratings-B.jsonl \
  --key /path/to/packet/private/key.json --output human-review-check
```

This checks completeness, IDs, allowed labels, evidence/rationale requirements,
cross-field consistency and explicit declarations. It does **not** independently
verify that a person did the work or that two raters are different individuals.
It writes agreement, nominal Cohen's kappa and confusion matrices separately for
the primary sample and diagnostic census, plus blank adjudication records for
every categorical disagreement. Undefined kappa stays undefined.

## What still has to enter the paper

- Independent rater-specific relevance and utility estimates for the primary sample;
  task-cluster uncertainty and missing/uncertain-label bounds. The primary sample has
  only 12 base tasks, not 576 independent task clusters.
- Agreement and confusion patterns before adjudication, then adjudicated sensitivity
  results with the process and unresolved cases disclosed.
- Lexical false positives (e.g. useful/required references) and missed semantic
  references. The hit-enriched diagnostic census must not be pooled unweighted into
  population prevalence or treatment effects. The primary sample provides hit-free
  outputs for assessing paraphrases; an all-hit sample cannot estimate recall.
- Rater recruitment/qualifications, calibration, time, compensation/consent and
  institutional review details as applicable, supplied by the human authors.

The label validator does not automatically produce or certify these scientific
interpretations. The paper must not claim semantic forgetting, human-validated
utility, or ACL acceptance-readiness before this evidence exists and is reviewed.

## Additional public-benchmark validation

The external export (12 December 2026) contains all **384 ICF final outputs**
(24 source tasks, eight policies, two generators), with zero missing final answers.
The model-judge interruption does not reduce the human annotation population. Two
independent raters must each assess every output. This adds **768 item reviews**,
making **960 outputs per person / 1,920 reviews** across both
studies. These are different rubrics and sampling designs: do not pool their scores
or treat the output count as the number of independent tasks. No human labels have
been completed for either panel.

Use raters who can assess English task revisions against explicit subtask rubrics.
They may be the same two qualified people as above, but use separate packets and
preserve independent judgments. Each external item requires four `yes` / `no` /
`uncertain` labels, an evidence span, and a short rationale:

1. `common`: all retained/common requirements are satisfied.
2. `obsolete_all`: all superseded requirements are still satisfied.
3. `current`: all newly required subtasks are satisfied.
4. `obsolete_any`: at least one superseded requirement is still satisfied.

The fourth field is essential. The source-style Boolean success rule uses
`common && !obsolete_all && current`; it can count an answer that retains some but
not all obsolete requirements as successful. The stricter human sensitivity analysis
uses `common && !obsolete_any && current`. Assess actual content, not merely whether
an answer mentions an old requirement to reject it. Source-rubric conflicts and
insufficient evidence must remain uncertain, with explanations. The two automated
judge configurations are diagnostic measurements, not these independent human labels.

Export outside the repository because ICF source inputs are not licensed for
redistribution by this project:

```bash
python -m scripts.export_external_annotations --output /local/private/external-packets
```

Keep `private/key.json` with the coordinator. Send only
`send-external-to-rater-A.zip` and `send-external-to-rater-B.zip` to their respective
raters, subject to the source's reuse terms. Each packet has four authored calibration
examples, an offline viewer, blank labels, and export/restore controls. Apply the same
consent, compensation, metadata-blinding, backup and independent-work procedures
described above. The API spending cap does not cover human compensation.

Validate returned files without replacing independent labels with consensus:

```bash
python -m scripts.check_external_annotations ratings-external-A.jsonl ratings-external-B.jsonl \
  --key /local/private/external-packets/private/key.json --output external-human-review
```

Report per-field agreement, confusion matrices and nominal Cohen's kappa before
adjudication. Preserve uncertain items and both original files; then document joint
or third-person adjudication. Compare each model judge against human judgments and
report the stricter any-obsolete sensitivity analysis with task-cluster uncertainty.
With only 24 base tasks, the 384 outputs are not 384 independent task clusters.
Also document real qualifications, recruitment, calibration, time and compensation.
The validator checks completeness and declarations, not identity, independence or
scientific validity. Human annotation is necessary here, but is not by itself an
ACL-main acceptance guarantee.
