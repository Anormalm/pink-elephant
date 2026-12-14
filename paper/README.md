# Paper and submission materials

**Active GEM draft:** [current-model held-out study](gem-current.pdf) or
[LaTeX source](gem-current.tex). See the [calibrated protocol and evidence](../studies/CALIBRATED_TRANSFER.md).
It excludes every task touched in the interrupted run. Historical papers below
are retained for provenance, not as additional observations or human validation.

**Current-model held-out study:** [report](frontier-transfer.pdf) and
[source](frontier-transfer.tex). The planned 55-task comparison halted under
its frozen rule; no confirmatory effect is reported. This is a feasibility
report, not a completed replacement for the historical workshop evidence below.

**Workshop draft targeting GEM:** [read the PDF](gem2027.pdf) or [edit the LaTeX source](gem2027.tex). Build from this directory with `tectonic gem2027.tex`. The paper combines archived generations with a [fresh flagship math replication](../studies/FLAGSHIP_MATH.md). The 944-review audit is pending, not a result. The previous main-conference manuscript remains a historical snapshot. No workshop submission has been made.

## Current publication direction and annotation handoff

The focused draft compares full history with specification rebuild on all three
math configurations, with AC3 Reset as the matched-task baseline. Other policy
results remain in the appendix and archive. For this paper, start with the
88 historical math outputs per rater (176 independent ratings by two people,
not 176 distinct outputs). They are already part of the 944 planned reviews;
they are not a new packet or a human evaluation of Astra.

Workshop revision: from the repository root, run
    python -m scripts.gem_sensitivity
to reproduce the post-hoc task-paired scoring interaction, discordance counts and
all-pairs ordering check from the archived external summary. The program makes
no network calls. The original endpoints remain unchanged; human validity is pending.

Run `python -m scripts.gem_marked_line` for the exploratory third-parser check.
It reads 288 saved full-history/rebuild answers and the frozen math references,
not annotation packets. The columns are Marker, marked-line fallback, and Last.
The [pre-return math readout plan](../studies/MATH_WORKSHOP_READOUT.md) is for
the coordinator, not the annotators.

Independent scorer implementation check (offline): with the Microsoft
`lost_in_conversation` checkout at `c865793fe34a929d316119b0451d01bd9183bcfd`,
run `python -m scripts.gem_upstream_check /path/to/lost_in_conversation` from
the Pink Elephant root. It verifies source hashes and uses the released math
evaluator directly on the 288 focal responses; it does not run upstream's
generative extraction stage. Expected correct counts (full, rebuild): GPT
(41, 43), DeepSeek (43, 45), Astra (42, 36). The item-level disagreements
with Last are 0, 0, and 5 respectively.

As of 12 December 2026, the active plan is a **workshop-first measurement paper**, not
an asserted ACL-main-ready mitigation. GEM at ACL 2027 is a candidate; its 2027 call,
deadline and track still require verification. The current [annotation audit](../studies/ANNOTATION_AUDIT.md)
assigns **472 outputs to each of two people (944 reviews)**, with no human labels yet.
It defers the older authored relevance/utility packet; do not combine the historical
960-output-per-person handoff below with the new assignment. Existing manuscript/PDF
from the historical track are retained; no claim of human validity is made.

The sections below describe the previous main-conference-formatted draft and its
historical validation workload, not a submission or an updated workshop manuscript.

## Empirical manuscript

The revised manuscript is **Separating Lexical Recurrence from Format Failure in Context-Reset Evaluation**, in `acl2027.tex`, formatted for an **ACL 2027 main-conference short paper**. It is **not yet scientifically submission-ready**: the [skeptical review](ACL_REVIEW.md) recommends reject on current evidence and records the repairs and remaining experimental gates. It uses the official anonymous ACL style; no submission has been made.

The completed primary panel contains 1,728 responses (576 episodes) across two model configurations. An explicitly post-hoc Haiku formatting-example ablation adds 216 responses (72 episodes). The interrupted first panel and connectivity checks contribute 554 additional archived responses, excluded from primary estimates. The paper reports no increase in exact target recurrence from the tested negative correction and shows that format-example removal can confound strict contract scores. Semantic relevance remains unmeasured.

The **completed held-out extension** adds 3,168 calls and 2,304 final answers across
three configurations, 48 new base tasks, six new families, two target variants and
eight matched-assignment arms. It requires actual solving without supplying gold.
Every final answer has zero exact target hits; strict/normalized success and costs
nevertheless differ markedly. DeepSeek's example-encoding gain disappears under the
frozen fence normalization, and its specification rebuilding trails full-history
refinement by 30.2 pp. The result is not a general mitigation win. Substantial unknown
content and cap-limited outputs qualify every capability comparison.

The **external replay** adds 48 public LiC math tasks and 24 ICF revision tasks, eight
policies and two model configurations: all **3,031 generation calls / 1,152 finals**
completed. AC3 Reset/Rewrite include the full core final-turn stages, and Self-Refine
uses separate feedback/revision for up to four cycles. Different prompts, serialization,
history construction and scoring make this a bounded algorithm comparison, **not a
full original-system or exhaustive SOTA reproduction**.

Rebuild ties AC3 Reset at 43/48 GPT and 44/48 DeepSeek math successes; the primary
differences have intervals [-8.3, 8.3] and [-6.3, 6.3] pp, not equivalence evidence.
GPT's rebuild-over-full-context gain shrinks from 18.8 to 4.2 pp under the separately
frozen last-number extractor. ICF judging is partial: 338 valid GPT judgments before
an API failure, and 384 DeepSeek judgments with 19 unparseable. The 46 missing GPT
slots remain unknown; judges disagree on 94/323 jointly valid items (29.1%).

The paper reports both solving panels and preserves pilot methods/results, complete
held-out findings and implementation fidelity in appendices. The exact outstanding
human work is **960 outputs each for two independent raters, 1,920 item reviews**
(576 authored plus 384 ICF outputs per rater), with zero labels completed; see
[HUMAN_ANNOTATION.md](HUMAN_ANNOTATION.md). Blank packets include calibration, offline
viewers, export/restore and a separate coordinator key.

Known reported charges across all stages total **$6.390764404**; conservative debit
is **$18.052080808**, below the original $25 total. This includes $12.781528808 settled
debit, the old $4.214784 ceiling and a new $1.055768 unknown-request reservation.
No request is in flight. Further paid dispatch is blocked pending reconciliation;
the unknown charge has not been silently released. Known charges are not an invoice audit.

Verification on 12 December 2026: all 182 tests, Ruff and both annotation-viewer
checks pass. The anonymous source builds a wheel that installs in a fresh environment
and passes the same tests; all five JSON analyses and the external display tables
reproduce byte-for-byte there. The manuscript has four pages containing main content
and 16 total pages, all rendered and visually inspected. The separate paper-source
archive compiles with identical extracted text. There are no unresolved citations
or overfull boxes. Benign underfull-box and bundled `lineno.sty` comment-encoding
warnings remain without observed rendering defects. These checks do not complete
human annotation or certify conference readiness.

Build from this directory with `tectonic --keep-logs acl2027.tex`. The results section inputs tables generated by `scripts/build_acl_report.py` from archived provider responses. Reproduction requires no inference key. The final-panel plan and the earlier operational amendment are retained under `studies/`; excluded connectivity and interrupted traces remain separate from primary estimates.

`references.bib` contains 23 entries. The manuscript's ten-work comparison distinguishes
full published systems, the earlier minimal adaptations, and the new complete bounded
final-turn algorithms. Selected primary methods/results sections and official code were checked,
with evidence scope recorded in [RELATED_WORK.md](RELATED_WORK.md). No cross-paper
score ranking or general SOTA superiority is claimed.

The new `scripts/audit_acl_evidence.py` reproduces first-turn contexts, decomposes strict failures, localizes target-bearing fields, and reports first-turn/leave-one-family-out diagnostics. Its results are explicitly post-hoc and preserve all frozen primary outputs. The previous submission ZIPs remain historical artifacts; revised bundles must be rebuilt with the current source and audit table.

Anonymous supplementary code, data, and paper-source archives are generated separately by `scripts/build_submission_bundle.py`. This removes direct repository-owner metadata and excludes Git history, credentials, and local paths. A human anonymity review remains necessary; the public GitHub repository and ordinary repository ZIP are not anonymous review artifacts. Generative assistance disclosure is separate from authorship: no AI author or commit co-author is added.

## Historical protocol snapshot

**After the Fix: Testing Semantic Persistence in LLM Workflows**

The following describes `main.tex`, the pre-inference protocol snapshot retained for provenance. It is superseded by `acl2027.tex` for the empirical submission, not silently rewritten to make its earlier plans look like completed experiments. Its no-model-results statements describe that earlier snapshot. Actual authors and affiliations remain unassigned.

### Historical contents (not current empirical status)

- `main.tex`: manuscript, planned methods, limitations, ethics, and readiness/annotation appendices.
- `references.bib`: 16 references checked against primary records; proceedings versions are used where verified.
- `RELATED_WORK.md`: dated literature map, close overlaps, evidence scope, and positioning.
- `RESEARCH_PLAN.md`: implementation gaps, experiment gates, and claims the eventual results must support.
- `acl.sty`, `acl_natbib.bst`: unmodified official ACL formatting files.

The runnable harness is in the parent directory. Version 0.2 now includes a separate controlled-text study, a 12-task suite, OpenRouter support, annotation-aware analysis, and new-span diagnostics. See [the pilot guide](../studies/README.md). The manuscript distinguishes these implemented components from naturalistic repair, genuine artifact handoffs, and empirical results that remain unavailable.

### Historical build

From this directory:

```bash
tectonic --keep-logs main.tex
```

Tectonic may need network access on its first run to obtain TeX dependencies. Alternatively, use a standard LaTeX installation or upload `main.tex`, `references.bib`, `acl.sty`, and `acl_natbib.bst` to an Overleaf project and select `main.tex` as the main document.

The template is in anonymous `review` mode. Do not modify the style files to force a page limit. The current document includes a visible draft-status statement and an evaluation-status section instead of fabricated results. Before any submission, complete the study, update the claims, verify the venue's current requirements, and perform a separate anonymity check.

## Template provenance

Official repository: https://github.com/acl-org/acl-style-files

Retrieved 4 December 2026 at commit `d5adc823ff0f80f98c80405ca0ab66c68e684409`. The two bundled formatting files retain their original contents. The official template supports XeLaTeX, which is the engine used by Tectonic.

### Historical pre-inference reproducibility status

The original audit used baseline `17374169c7d2c2d5c42a6d7b76c08aff208bb6d6`; the controlled pilot is in version 0.2. Only echo smoke traces are available. Echo results and unit tests are software checks, not empirical evidence about language models. See `RESEARCH_PLAN.md` before collecting data or interpreting existing summaries.

Validation on 11 December 2026: all 91 unit tests and Ruff checks pass; the full 216-call offline panel completed; the version 0.2 wheel builds and installs in a fresh environment. The expanded ten-page PDF compiles, has no unresolved citations or overfull boxes, and all pages were visually inspected. The compiler still emits underfull-box warnings and a bundled `lineno.sty` encoding warning, with no corresponding missing glyph observed. These software checks are not model-performance results.
