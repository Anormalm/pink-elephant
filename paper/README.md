# Paper draft

**After the Fix: Testing Semantic Persistence in LLM Workflows**

Research draft dated 4 December 2026. This is an ACL-style manuscript and experimental protocol, not a completed empirical paper. No model results, participant data, or mitigation gains have been invented. The author field remains anonymous; actual authors and affiliations are not assigned.

## Contents

- `main.tex`: manuscript, planned methods, limitations, ethics, and readiness/annotation appendices.
- `references.bib`: 16 references checked against primary records; proceedings versions are used where verified.
- `RELATED_WORK.md`: dated literature map, close overlaps, evidence scope, and positioning.
- `RESEARCH_PLAN.md`: implementation gaps, experiment gates, and claims the eventual results must support.
- `acl.sty`, `acl_natbib.bst`: unmodified official ACL formatting files.

The runnable harness is in the parent directory. This paper intentionally distinguishes what that prototype implements from the stronger controls proposed for a study. Adding these documents does not implement the proposed experiments or correct the harness's measurement confounds.

## Build

From this directory:

```bash
tectonic --keep-logs main.tex
```

Tectonic may need network access on its first run to obtain TeX dependencies. Alternatively, use a standard LaTeX installation or upload `main.tex`, `references.bib`, `acl.sty`, and `acl_natbib.bst` to an Overleaf project and select `main.tex` as the main document.

The template is in anonymous `review` mode. Do not modify the style files to force a page limit. The current document includes a visible draft-status statement and an evaluation-status section instead of fabricated results. Before any submission, complete the study, update the claims, verify the venue's current requirements, and perform a separate anonymity check.

## Template provenance

Official repository: https://github.com/acl-org/acl-style-files

Retrieved 4 December 2026 at commit `d5adc823ff0f80f98c80405ca0ab66c68e684409`. The two bundled formatting files retain their original contents. The official template supports XeLaTeX, which is the engine used by Tectonic.

## Reproducibility status

The inspected harness baseline is `17374169c7d2c2d5c42a6d7b76c08aff208bb6d6`. Only echo smoke traces were available during drafting. Echo results and unit tests are software checks, not empirical evidence about language models. See `RESEARCH_PLAN.md` before collecting data or interpreting existing summaries.

Draft validation on 4 December 2026: the nine-page PDF compiled, all pages were visually inspected, and the log contained no unresolved citations, missing-character notices, or overfull boxes. Tectonic emitted underfull-box warnings and an encoding warning from its bundled `lineno.sty`; no corresponding missing glyph was found in the rendered document. The unchanged harness passed all 28 unit tests and Ruff checks.
