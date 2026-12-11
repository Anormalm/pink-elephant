# Skeptical ACL review and revision record

Date: 11 December 2026. This is an internal adversarial review, not an external peer review or an acceptance prediction.

## Update after the completed held-out extension

**Recommendation remains: do not call this final or ACL-main-ready.** The evidence is
materially stronger, but the narrow measurement contribution and missing human/external
validation remain substantial weaknesses. The original review below is retained as a
historical record, not a claim that the new experiments were never performed.

### What is now fixed or substantially improved

- A pre-inference frozen suite adds 48 genuinely new task instances in six new families,
  two target variants, and no supplied gold answers. All 3,168 calls / 2,304 finals
  completed across three model configurations, with raw request/response provenance.
- Example encoding now holds unrelated-example facts and roles fixed. Full history,
  reset, faithful condensation, user-only rebuilding and generic refinement share the
  same assignments; the latter three have equal two-call/output caps. Costs and actual
  tokens are reported, rather than calling them equal compute.
- The primary comparison, unknown outcomes, task-cluster resampling, family exclusions
  and annotation sampling rule were defined before outputs were inspected. The frozen
  protocol was pushed before inference; the results are not a public preregistration.
- Exact annotation packets and a validator exist: 576 outputs per rater, two independent
  raters, 1,152 reviews, no extra hit-census cases. **Zero labels are complete.**
- All 146 software tests and full-repository Ruff pass locally. The new summary and all
  three result tables reproduce byte-for-byte from archived responses without inference.

### What the actual evidence says

All 2,304 finals have zero exact target hits, so this panel provides no observed lexical
mitigation ranking. GPT, Haiku and DeepSeek have 336, 41 and 387 strict joint successes
out of 768; these are not intrinsic reasoning-accuracy estimates. Content is unknown for
31, 429 and 19 finals under the frozen parser, and final-stage token limits affect 1,
104 and 7 outputs. Calling the unparsed answers wrong would overstate failure.

DeepSeek's +10.4 pp strict example-encoding gain vanishes after fence normalization
(52/96 in both exposed arms). Haiku's reset benefit changes from +12.5 pp strict to
-8.3 pp normalized joint success. Its rebuild-over-summary strict benefit is entirely
in object transfers and disappears when that family is omitted. DeepSeek rebuilding
trails full-history refinement by 30.2 pp [-41.7, -18.8], consistently negative under
family exclusion. No result licenses a claim that rebuilding generally helps or that
the full published systems were beaten.

### Remaining reject-level concerns and exact next evidence

1. **Semantic/utility validity:** complete the two independent human files and report
   relevance, usefulness, agreement, uncertainty and adjudication. Zero exact hits do
   not exclude paraphrases or establish useful output. The sample contains 12 base-task
   clusters, not 576 independent tasks. See [the handoff](HUMAN_ANNOTATION.md).
2. **Novelty and baseline fidelity:** the central lexical/semantic and format/content
   distinctions are established. The extension is a small, reproducible case study,
   not a new mechanism. The AC3-inspired rebuild omits its analyzer/retention/gating;
   generic refinement omits Self-Refine's separate feedback procedure. Full-system
   reproductions, schema enforcement and tuned/decoupled-generation baselines remain absent.
3. **External validity:** no public-benchmark transfer, naturalistic repair, actual
   generated-memory transmission, or live coding-agent result exists. The latest user
   task is always self-contained and explicitly outranks prior assistant claims; real
   referential work can require assistant-side state. The 768-token cap particularly
   limits Haiku, so model-capability comparisons would be misleading.
4. **Original hypothesis:** this extension tests format/context policies, not a new
   negative-versus-neutral wording contrast. It does not repair the pilot's sparse,
   family-sensitive evidence about correction wording.

The original $25 total budget was respected. New reported charges are $3.238663114;
all-stage known charges are $5.356817514 and the conservative ledger debit is
$14.928419028, including the old ambiguous ceiling. No further paid batch was selected
after seeing these outcomes. Human annotation alone is not an acceptance guarantee.

## Original pre-extension review (historical)

## Recommendation: reject in the current form

The topic is clearly NLP. Venue fit is not the obstacle. The current evidence does not yet justify calling this an ACL-main-ready empirical submission, including as a short paper. The earlier “final” designation described a finished software/document package, not adequate scientific validation; it was premature as a submission-readiness claim.

### Summary and strengths

The work audits correction/context policies on 12 supplied-answer tasks and two hosted model configurations. It releases real traces, frozen configurations, failure records, a matched-target-count wording contrast, and reproducible analyses. Operational exclusions are disclosed. The paper distinguishes lexical matches from semantic judgments and software tests from model evidence. These are useful engineering and reporting strengths.

### Major weaknesses, in priority order

1. **Incremental novelty and missing competitive baselines.** The paper originally overlooked structured-output research that directly anticipates its strongest observation. [Schall and de Melo](https://aclanthology.org/2025.ranlp-1.124/) address examples and format/content interactions; [AloLab](https://arxiv.org/abs/2605.02363) includes fence-induced compliance failure; [Format Tax](https://proceedings.colm.cc/paper_files/paper/2026/file/ccf4d038975434f974374fcc18119e4d-Paper-Conference.pdf) separates formatting interventions. The revised paper credits these findings and claims only a context-policy case study. It still has no head-to-head result against a published method.
2. **A ceiling task cannot establish useful repair.** Every prompt supplies the correct answer. All parseable results match it. The main outcome is largely serialization of supplied information, not independent correctness, useful artifact quality, or realistic error recovery. More repetitions of these fixtures cannot fix that construct-validity problem.
3. **The causal formatting mechanism is unidentified.** Retaining the faulty draft also retains a complete output example. The post-hoc clean example simultaneously adds correct facts, message roles, length, and structure. The observed bundle effect is real for this sample, but “reset removes useful formatting” is a candidate explanation, not an isolated mechanism. No matched-format factorial was run.
4. **Weak support for the wording result.** There are 12 task clusters, only three shared families, and sparse hits. A new audit finds that Haiku's negative-minus-neutral estimate changes from -2.8 pp to +4.2 pp when aggregation is omitted. Two tasks account for 16/19 hit-bearing responses. A bootstrap interval containing zero does not establish equivalence or refute backfire in other settings.
5. **No semantic endpoint.** All 19 target-bearing responses place the phrase in descriptive text. The background note explicitly discusses its absence. Calling these mentions irrelevant or erroneous would require contextual judgments. No paraphrase recall, blinded human annotations, agreement estimate, or prose-utility score exists.
6. **Limited external validity.** Two economical hosted configurations are not state-of-the-art model coverage; authored notes are not generated memory; the coding-agent adapters have not been evaluated live. Public benchmark transfer and an independently designed held-out set remain absent.

### Questions a reviewer would ask

- Does a reset help after every arm receives the same safe example and current facts?
- Does the effect survive a different output format, schema-enforced decoding, prompt paraphrases, and held-out task/target crossings?
- Does a human find the target reference gratuitous, useful as a caveat, or requested by the supplied note?
- Does reconstruction beat full context, deletion, and faithful condensation under equal call/token budgets?
- Does the purported mitigation preserve task-solving and legitimate historical constraints rather than simply reduce words?

## Repairs completed without new inference

- Retitled and reframed the paper as a measurement case study, removing the broad repair implication and explicit state-of-the-art claims.
- Added a nine-work scope/baseline comparison in the manuscript and four structured-output references. Published results on different tasks are not presented as comparable scores.
- Added a deterministic, tested audit of every released primary/post-hoc response: mutually exclusive error categories, unknown content outcomes, field localization, first-turn checks, task-level counts, and leave-one-family-out estimates.
- Confirmed all 36 clean/reset first-turn pairs per model are byte-identical; the eight named conditions contain only seven distinct initial policy settings.
- Preserved raw responses and original strict scores. The 12 still-unparseable Haiku responses are explicitly unknown in content, not silently repaired or scored correct.
- Preserved the post-hoc status of the example experiment and new audit. No new human labels, independent review, paid experiments, or benchmark victories were manufactured.

## Required evidence before calling the submission final

This is a go/no-go checklist, not completed work or a new authorization to spend.

1. **Freeze a primary claim and held-out design.** Choose either a measurement paper or a mitigation paper. Create task families that require solving, not copying; cross target identity with tasks; separate development and evaluation. Choose a practical effect/equivalence margin and plan sample size using task-level uncertainty rather than the number of turns. Adding synthetic variants alone is not broader coverage.
2. **Run a matched-control study.** Cross contamination with demonstration presence while holding current facts and roles fixed. Include an unrelated example to distinguish format transfer from answer repetition, and a length control. Treat structured decoding and two-pass formatting as separate factors with disclosed costs. Evaluate every assigned outcome; do not select only successful repairs.
3. **Add competitive inference-time baselines.** Full history, reset/deletion, faithful condensation, and specification reconstruction are mandatory comparators for a context-management claim. Reproduce AC3 if feasible, or clearly name an inspired adaptation. DPF requires a trained checkpoint/training setup and is not interchangeable with negative prompting. If the claim remains formatting-specific, include schema enforcement and a development-tuned prompt/decoupled-generation baseline. Never call these comparisons “SOTA” without a common protocol.
4. **Obtain independent relevance and utility labels.** Use at least two qualified human annotators blinded to condition where feasible; include hit-free and paraphrase candidates, legitimate regression references, and uncertainty labels. Report agreement, disagreements, adjudication, sampling weights, and false-positive/negative analysis. Tool exports are not completed annotations.
5. **Replicate externally.** Evaluate an eligible public benchmark split and a held-out constructed set with multiple model families, including a current capable configuration. Choose exact models and estimate cost before calls. Do not retry the restricted Google route or exceed the original approved budget.
6. **Re-review the actual evidence.** If effects remain tiny or depend on one family, retain the negative/inconclusive conclusion and consider a narrower venue; better prose cannot turn absent evidence into an ACL-main contribution.

The manuscript, audit, and software are revised artifacts. Scientific readiness remains blocked by these unperformed studies, not by formatting, packaging, or CI.

## Revision verification

All 114 unit tests and Ruff pass. The wheel installs in a fresh environment; the extracted anonymous code/data package passes the same tests and reproduces the new audit. All three JSON analyses reproduce byte-for-byte from archived responses. The revised official-style PDF has four pages of main content and seven total pages; all pages were visually inspected. There are no unresolved citations or overfull boxes. Underfull-box and the bundled `lineno.sty` comment-encoding warning remain without observed rendering defects. No new paid inference or human annotation was performed during this review.
