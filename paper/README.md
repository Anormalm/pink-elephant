# Paper draft

**After the Fix: Testing Semantic Persistence in LLM Workflows**

Research draft revised 11 December 2026, with related work reviewed through 4 December. This is an ACL-style manuscript with an implemented development pilot, not a completed empirical paper. No model results, participant data, or mitigation gains have been invented. The author field remains anonymous; actual authors and affiliations are not assigned.

## Contents

- `main.tex`: manuscript, planned methods, limitations, ethics, and readiness/annotation appendices.
- `references.bib`: 16 references checked against primary records; proceedings versions are used where verified.
- `RELATED_WORK.md`: dated literature map, close overlaps, evidence scope, and positioning.
- `RESEARCH_PLAN.md`: implementation gaps, experiment gates, and claims the eventual results must support.
- `acl.sty`, `acl_natbib.bst`: unmodified official ACL formatting files.

The runnable harness is in the parent directory. Version 0.2 now includes a separate controlled-text study, a 12-task suite, OpenRouter support, annotation-aware analysis, and new-span diagnostics. See [the pilot guide](../studies/README.md). The manuscript distinguishes these implemented components from naturalistic repair, genuine artifact handoffs, and empirical results that remain unavailable.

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

The original audit used baseline `17374169c7d2c2d5c42a6d7b76c08aff208bb6d6`; the controlled pilot is in version 0.2. Only echo smoke traces are available. Echo results and unit tests are software checks, not empirical evidence about language models. See `RESEARCH_PLAN.md` before collecting data or interpreting existing summaries.

Validation on 11 December 2026: all 91 unit tests and Ruff checks pass; the full 216-call offline panel completed; the version 0.2 wheel builds and installs in a fresh environment. The expanded ten-page PDF compiles, has no unresolved citations or overfull boxes, and all pages were visually inspected. The compiler still emits underfull-box warnings and a bundled `lineno.sty` encoding warning, with no corresponding missing glyph observed. These software checks are not model-performance results.
