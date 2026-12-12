# Coordinator handoff: 944 independent item reviews

Prepared 12 December 2026. This is a **post-outcome diagnostic annotation plan**, not
a preregistered experiment, new inference batch, or completed human evaluation.
There are **472 unique outputs**, each assigned to two independent people, for
**944 item reviews**. Labels completed: **zero**. Calibration/adjudication are extra.
No annotation recruitment, payment, API calls, submission or consent is performed.

## Current scope (replaces the earlier handoff)

- Every one of the 384 external ICF outputs: 24 tasks x 8 policies x 2 generators.
  Include outputs whose model judges failed, disagreed or were missing.
- Every one of the 24 external math outputs where ANSWER-marker correctness and
  last-number correctness disagree (19 GPT, 5 DeepSeek).
- 64 agreement controls: four per model/policy cell. Start with up to two
  agreement-correct and two agreement-incorrect outputs. Fill any shortfall from
  the other stratum, then select by the frozen hash order. No manual substitution.
- Both annotators see the SAME 472 outputs in different fixed orders. Public
  correctness scores, selection stratum, model and intervention are not in packets.
- Revision review requires a label and evidence for EACH source requirement, with
  four all/any summaries derived from those labels. This is more than 944 clicks;
  the verified export contains **3,792 individual revision-requirement labels per
  person**, plus math judgments, conflict flags and evidence/rationale. Time a first
  block before agreeing on a completion schedule; this is not a quick 944-click task.

The earlier 576-output authored relevance/utility packet is **deferred**, not labeled
or silently canceled in the old protocol. Its semantic/utility claims remain
unvalidated. Do not send those older packets as part of this 944-review task.
All previous exporters, protocols and empirical results remain preserved.

## Files to hand out and keep private

| File | Who gets it |
| --- | --- |
| `send-audit-to-rater-A.zip` | Person A only |
| `send-audit-to-rater-B.zip` | Person B only |
| `private/key.json` | Coordinator only: mapping, automatic scores, weights |
| `private/CALIBRATION_KEY.md` | Coordinator; discuss after independent practice |
| `manifest.json`, `COORDINATOR.md` | Coordinator, not raters |

Each rater ZIP contains a standalone offline HTML viewer, `INSTRUCTIONS.md`, nine
authored practice examples in `CALIBRATION.md`, and a blank JSONL backup. The viewer
embeds the instructions and data: no server, install, account, AI tool or network is
needed. Raters must UNZIP first, then open their assigned HTML in a desktop browser.
Every displayed input is untrusted DATA, rendered as text rather than executable HTML.
Do not ask the annotators to browse the repository; it reveals hypotheses/results.

Private packets contain ICF source inputs. This project found no upstream license
authorizing redistribution. Check the source terms/obtain any needed permission before
sharing with the chosen annotators; do not publish packets, mappings or personal data
in GitHub, issues, public supplementary files, or third-party AI services. The public
repository contains tooling, authored instructions and a source-free export manifest.

## Your next actions

1. Recruit **two distinct, independent English-proficient people**, comfortable with
   arithmetic and judging task requirements. ICF includes subjective literary styles;
   explain uncertainty rather than requiring unsupported expertise. Prefer people
   not involved in choosing the hypothesis. Record actual qualifications/relationships.
2. Arrange appropriate consent, confidentiality, fair compensation where applicable,
   withdrawal/break arrangements, and any institutional requirements. Do not assume
   the $25 API cap pays for human work. No funds have been authorized or spent here.
3. Privately send the matching ZIP to each person. Use codes A and B (or distinct
   assigned pseudonyms), not personal identifiers in JSONL. Keep the private key.
4. Ask them to read instructions and independently attempt the nine calibration
   examples. Discuss definitions using the coordinator key before study annotation.
   Log and apply any rubric clarification consistently to both people. No study-item
   discussion, score chasing, or model-based labeling is permitted.
5. Time a first block of about 20 study reviews to estimate workload, without examining
   their aggregate outcome direction. They may take breaks and return later. Export
   private JSONL backups every block/session; local browser storage is not durable.
6. Each rater completes 472/472, checks the personal/no-LLM attestation, and returns
   `ratings-audit-A.jsonl` or `ratings-audit-B.jsonl` through a private channel. Collect
   time, calculator use, conflicts and any unblinding separately. Do not post labels
   or identifying information publicly by default.
7. Preserve the two independent final files before discussion. Run the validator below.
   Agreement, confusion matrices and nominal kappa come BEFORE adjudication. The
   validator records file hashes, leaves originals untouched, and creates only blank
   adjudication slots. It cannot certify identity, independence or label correctness.
8. Resolve disagreements AND agreed uncertainty/source conflicts/compatible-old flags with a third qualified
   person, or documented joint adjudication after freezing originals. Keep a separate
   adjudicated record; retain unresolved cases and original labels, never force consensus.
9. Return the two files, validator output, separate adjudication and recruitment/time/
   consent/compensation details to the study coordinator for the paper analysis. No
   model rerun is needed. Reporting and any further experiment require a separate step.

## Export and validate (coordinator commands)

From the repository root, in its installed Python environment:

```bash
# Entirely offline when the previously verified source cache is present.
python -m scripts.export_audit_annotations --output /absolute/private/audit-944

# After both people return completed files; output must be a NEW private directory.
python -m scripts.check_audit_annotations \
  /absolute/private/returns/ratings-audit-A.jsonl \
  /absolute/private/returns/ratings-audit-B.jsonl \
  --key /absolute/private/audit-944/private/key.json \
  --output /absolute/private/audit-944-review
```

If reproducing on a fresh checkout, `python -m scripts.prepare_external --fetch`
retrieves public source files at pinned hashes; this uses network, not paid inference.
The exporter itself never fetches data or accesses credentials. It audits existing
generation algorithms and source hashes, requires the complete frozen population,
rejects a different sample size, and refuses output inside the public repository.
It will not overwrite an existing handoff. Re-export with unchanged inputs produces
byte-identical ZIPs and IDs. Changing data/instructions/viewer changes the packet ID,
so backups from different versions cannot silently mix.

## Sampling and analysis safeguards

The frozen rule is in `annotation-audit-plan.json`. Selection follows already observed
automatic outcomes; this is diagnostic, NOT independent held-out confirmation.
The math population contains 768 outputs: 24 disagreements plus 744 agreements.
Within each model/policy/agreement-correctness stratum, the key records population N,
sample n, inclusion probability n/N and inverse-probability weight N/n. Census items
have probability/weight one. Every nonempty agreement stratum is sampled. Pooling
the 88 math items without weights would overrepresent extractor disagreements and
rare errors. Keep all assigned task clusters, and use a design-aware, source-task-
cluster analysis for population contrasts; the checker supplies descriptive agreement,
not final treatment effects or calibrated confidence intervals.

Report both raters before adjudication, per-requirement and derived ICF judgments,
source conflicts, unknowns, and the any-old-requirement endpoint. A fulfilled old-only
requirement can remain compatible with the current task (such as a relaxed word limit).
The compatibility flag and per-requirement evidence must be adjudicated before labeling
this as inappropriate persistence; neither all-old nor any-old alone establishes a
forgetting failure. Preserve their raw diagnostic values. Agreement is not
correctness. For math, distinguish intended final answer, source-reference validity,
content correctness and requested format; do not assume last-number extraction is
ground truth. Do not change the frozen primary automatic scores retrospectively.
The selection manifest reports the number of distinct selected task clusters; outputs
sharing a task/prefix/model are not independent repetitions. Annotation alone cannot
establish a general forgetting mechanism, a causal formatting explanation or SOTA.

## Workshop-first publication plan

A focused, human-validated measurement/reproducibility paper is a more proportionate
current goal than an ACL-main mitigation claim. Target **GEM at ACL 2027**, subject to
its actual call and scope: the official [ACL 2027 workshop list](https://2027.aclweb.org/program/workshops/)
confirms the sixth GEM workshop and gives workshop dates of August 18–19, 2027.
As checked on 12 December 2026, the [GEM call page](https://gem-workshop.com/call-for-papers)
still describes 2026, including benchmarking critiques, human evaluation and
measurement. That supports topical fit, NOT a verified 2027 deadline, page limit,
track, or acceptance promise. Check the 2027 workshop-specific call before submission;
do not use the ACL main-conference deadline or an old workshop deadline.

EvalEval is another topical series to consider if a suitable future call appears;
the [official ACL 2026 listing](https://2026.aclweb.org/program/workshops/) describes
its methodological evaluation focus. No next-edition availability or deadline is
asserted here. Workshop publication is distinct from an ACL main-conference paper.
Choose archival versus non-archival only after checking the actual call and future
submission plans. Preserve candid null results and implementation boundaries. The
existing manuscript/PDF is not newly submitted, validated or workshop-ready just
because these packets exist. Zero human labels remain completed at this handoff.
