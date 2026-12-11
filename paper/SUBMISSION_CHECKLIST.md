# ACL 2027 submission handoff

**Status after external replay (12 December 2026): not final / not ACL-main-ready.**
The authored 3,168-call panel and external 3,031-call generation panel are complete;
ICF model judging is partial, and independent semantic/prose-utility annotation
remains absent. See [ACL_REVIEW.md](ACL_REVIEW.md) for
what the new evidence fixes and what it does not. A completed package, anonymity
pass, or green CI is not an acceptance-readiness assessment.

Target: **ACL 2027 main-conference short paper**, submitted through the January 2027 ARR cycle. This choice reflects the narrow controlled-pilot contribution; it is not an acceptance prediction. A long-paper main-track claim would require substantially broader evidence.

Official requirements checked 11 December 2026:

- [ACL 2027 main call](https://2027.aclweb.org/calls/main/): short papers have four pages of main content; references and appendices are separate. ARR deadline: **4 January 2027, 23:59 UTC-12** (5 January, 19:59 China Standard Time). Commitment deadline: 15 March 2027. Recheck the official page before acting.
- [ARR call and policies](https://aclrollingreview.org/cfp): use the official unmodified ACL template and anonymous review mode; include a dedicated Limitations section before references. Limitations and end-of-paper ethical discussion do not count toward the main-content limit.
- Supplementary code and data should be separate, anonymized archives. The public repository and ordinary source ZIP identify the project owner and must not be used as anonymous submission links.
- All human authors must verify methods, outputs, citations, and interpretation; confirm the author list, affiliations, conflicts, and complete OpenReview profiles. No human author identity or contribution has been invented. No model is listed as an author or git co-author.
- ARR requires disclosure of substantive generative writing/coding assistance. The manuscript includes an accurate scope statement; authors should mirror it in the Responsible NLP Checklist and adjust it if their subsequent work changes the scope. No human semantic annotations are claimed.
- Confirm the reviewing/service-contributor requirements, submission fields, no-simultaneous-submission rule, and any applicable prior-review history directly in ARR. This repository cannot attest to a person's availability, eligibility, or conflicts.
- Choose and verify any code/data reuse license before making an open-licensing claim; this work does not assign one on the author's behalf.

## Scientific scope to preserve during final author review

The extension has 48 base tasks in six families, two target variants, eight arms and
three economical configurations. All 2,304 finals have zero exact target hits, while
strict success and parser-conditioned content outcomes vary. DeepSeek's primary
encoding gain disappears after the frozen fence normalization; specification rebuilding
does not dominate equal-call refinement. Do not market these findings as semantic
forgetting or superiority over the full published AC3/Self-Refine systems.

The sampling rule and seed were frozen before new inference; analysis software was
developed before behavioral inspection, and outputs were inspected only after all
three authored-panel terminal logs. That panel is not an external benchmark or a public preregistration.
The tested output cap and incomplete parsing materially affect interpretation.

The separate external protocol was also frozen before inference and inspected only
after four terminal logs. It adds 48 LiC math and 24 ICF revision tasks, eight policies
and two configurations. Rebuild and AC3 Reset tie in aggregate marker accuracy, not
equivalence; GPT's rebuild-over-full-context difference is extractor-sensitive.
AC3 core final-turn stages and bounded Self-Refine are present, but original-system
code/prompts, full benchmark protocols and all SOTA methods are not reproduced.
Compute differs. GPT judging stops at 338/384; 19/384 DeepSeek judgments fail parsing.
All missing/invalid labels remain unknown; 94/323 jointly valid judgments disagree.

**Exact outstanding annotation:** two independent qualified raters must each review
**960 outputs (1,920 item reviews)**: 576 authored plus 384 external ICF outputs.
There are no missing final-answer slots. The authored rubric requires relevance,
stance and artifact usefulness; the external rubric requires common/new task success,
all-obsolete and any-obsolete retention. Both require evidence and rationale.
Save independent files, measure agreement, then adjudicate disagreements; do not invent
completed labels. See [HUMAN_ANNOTATION.md](HUMAN_ANNOTATION.md) for the handoff, validation
command, sampling caveats and human recruitment/consent/compensation responsibilities.

**Budget status:** all-stage known charges $6.390764404; conservative debit
$18.052080808 of the original $25 total, including the old ceiling and new unknown
request. Do not clear the unknown reservation or launch another paid batch without
reconciliation and a separately justified protocol. Invoice reconciliation is incomplete.

### Earlier pilot scope (not changed by the extension)

The panel is an exploratory development study of 12 authored task/target pairs. Three repetitions and three probes do not increase the number of independent task clusters. The supplied correct answer makes the contract outcome a continuation/preservation check, not independent reasoning accuracy. Authored notes are repeated prompt material, not naturally generated artifacts. Exact lexical recurrence is not semantic fixation, irrelevance, or repair failure. The note itself emphasizes the target's absence, so repeating it can be contextually responsive.

Do not replace these caveats with stronger causal, utility, production-agent, or general forgetting claims. Do not call the frozen configuration a public preregistration. No paper has been submitted by the development agent.
