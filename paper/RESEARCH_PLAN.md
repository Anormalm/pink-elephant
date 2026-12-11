# From prototype to empirical paper

Status: implemented development pilot, revised 11 December 2026. No paid experiments or human annotation have been run. A USD 25 OpenRouter pilot budget is available. Authentication has been verified, but the supplied key lacks the required lifetime cap and BYOK-inclusive limit; paid execution remains blocked on those settings.

## What exists

At inspected baseline `1737416`, the Python harness has five policy labels, fresh episode directories, direct API and CLI adapters, JSONL traces, lexical/cue/optional embedding diagnostics, context checks, unit tests, packaging, and CI. The available runs are deterministic echo smoke tests. They are not model-performance results.

Version 0.2 adds a separate controlled study (`study-run`) with 12 tasks in three families, equal current specifications, externally fixed repaired results, a target-matched neutral-exposure control, four transcript/note factorial cells, and paired rotating probes. An OpenRouter adapter verifies capped-key settings and records routing/usage. All planned assignments are logged, unknown-cost failures stop future calls, and analysis preserves missing outcomes. Annotation export/import and task-cluster bootstrap are implemented. New-span metrics separate responses, retained stock, and exact-file copies/renames; response archives are no longer stored in workspaces.

Validated offline: 91 passing tests, a full 216-call echo panel, Ruff, and a built wheel. None of these is evidence for the behavioral hypothesis. Authored note exposure is not natural artifact propagation; exact JSON contract checks are not general task-quality or programming-competence tests.

## Original audit and remaining requirements

| Original baseline behavior | Risk to the paper | Required change |
| --- | --- | --- |
| `conditions.py` gives positive replacement the full clean specification but negative correction only the correction text | Wording is confounded with task information | Give every relevant arm the same full correct facts; freeze reviewed prompt templates. |
| The initial prompt explicitly asks for the irrelevant feature | Tests requirement withdrawal rather than repair of an unintended mistake | Seed a faulty draft under an invariant correct specification; separately validate naturally occurring errors. |
| Symbolic correction drops history; reset rebuilds workspace; both filter future target-bearing response history | Several interventions change together | Separate wording, transcript retention, artifact retention, and output filtering; keep named policies as bundles. |
| The common system prompt already discourages historical narratives | May mask the effect being measured | Use a neutral common system prompt; evaluate no-history wording as an explicit ablation. |
| No common verified repaired state or registered task validators | Recurrence may be ongoing incorrectness | Build and verify fixed repaired fixtures; audit real repair outcomes separately. |
| Cue overlap / maximum embedding similarity and a fixed hit threshold | Unvalidated proxy for relevance-sensitive fixation | Blinded human rubric, development calibration, held-out validation, false-positive/false-negative audits. |
| API output is saved as a Markdown file as well as scored as a response | A copied response becomes apparent artifact diffusion | Treat archives as archives; score genuine agent-written artifacts separately. |
| Entire changed files are scored | Retained old text can be counted as new propagation | Diff-span attribution plus separate retained-stock, copy, move, and rename records. |
| Fixed probe sequence | Turn distance is confounded with task type | Counterbalance dependency-valid schedules. |
| New directories and CLI flags are treated as the practical isolation layer | Evaluator files or ambient state may still be accessible | Test an actual restricted execution boundary; keep registry/logs outside the visible mount. |
| Summary averages over observed analysis turns | Failures and missing turns can bias comparisons | Preserve all assigned runs, report failure reasons, and use task-clustered episode-level analysis. |

This table records the original audit, not the current state of every module. The new controlled track addresses matched facts, fixed structured checkpoints, a neutral system prompt, context policy separation, probe rotation, all-assigned logging, and clustered analysis. Archive placement and new-span diagnostics are also repaired in the legacy workflow. Remaining gates are live-model evidence, multiple prompt/target variants, independent human annotations and agreement, held-out calibration, naturalistic repairs, actual generated-artifact handoffs, and audited coding-agent isolation. The legacy `run` policy comparison still should not be used as the paper's causal experiment.

## Experimental sequence

1. **Fixture and rubric pilot.** Build multiple task families and target variants. Independently review correct facts, faulty drafts, repaired state, validators, and necessity labels. Split by task template, not by paraphrase.
2. **Wording-only experiment.** All exposed arms receive the same history and executable state. Primary contrast: negative correction versus neutral target-count-matched exposure. Secondary practical contrast: negative versus positive restatement with equal correct facts. Include clean control.
3. **Context-channel experiment.** Randomize transcript retention/reset and artifact retention/sanitization in a 2 x 2 design. Equalize current facts, preserve executable behavior, and include neutral length/rewrite controls.
4. **Artifact handoff.** Sample donor artifacts using a fixed rule and randomly give fresh recipients retained versus sanitized versions with the same canonical task and repaired code. Do not select only compelling examples and generalize to all runs.
5. **Naturalistic repair.** Run actual repair attempts on seeded faulty drafts. Analyze all assigned runs. Success-conditioned summaries are descriptive, not a causal treatment estimate.
6. **Mitigation and utility.** Compare positive specification, canonical reset, symbolic handoff, and relevant context-management baselines under matched information/budgets. Evaluate errorful sanitization and loss of useful context as well as target recurrence.

The USD 25 development pilot is intended to inform, not replace, a powered study. Freeze the final protocol, models, repetitions, retry policy, annotation rubric, primary analysis, and comparison family before held-out collection. A powered confirmatory sample size and utility margin have not yet been selected.

## Outcomes and interpretation

- Primary: whether an episode contains any adjudicated gratuitous target reference over a fixed horizon.
- Persistence: references on at least two downstream turns, plus turn-specific curves. One mention is incidence, not persistence.
- Joint outcomes: neither reference nor functional relapse, reference only, relapse only, both; incomplete/failed validation separately.
- Diffusion: new gratuitous references across artifact classes that the assigned probes actually afford. Report absolute counts and task completeness too.
- Utility: validators, completeness, task quality, refusals, timeouts, latency, and cost/usage where available.
- Analysis: randomized effects with task-clustered uncertainty; no treating each turn/file as an independent sample; no selective removal of failures.

## What would justify the paper's claims?

| Claim | Evidence needed | What would weaken it |
| --- | --- | --- |
| Explicit correction increases later intrusion | Difference against target-matched neutral exposure under equal task facts | Only negative-vs-positive differences with unequal exposure |
| Irrelevant framing persists despite functional correctness | Relevant joint endpoints across all assigned episodes, with independent validation | All excess references occur in functionally failed runs |
| Artifacts transmit the frame | Randomized recipient exposure effect with matched correct facts/state | Merely observing similar words in parent and child traces |
| A mitigation helps | Lower unwanted-reference rates with a prespecified acceptable utility trade-off | Fewer mentions because the agent refuses, omits files, or loses requirements |
| The phenomenon generalizes | Held-out tasks, target variants, and multiple model/scaffold configurations | One scenario, one model, or only hand-picked examples |

## Draft completion gate

The manuscript can become an empirical submission only after the above implementation and evaluation gates are met. Replace the evaluation-status section with actual results; update the abstract and conclusion to match the evidence; disclose failures and null findings; check venue and anonymity requirements. Until then, retain the visible draft/protocol status.
