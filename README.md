# Pink Elephant

**Current workshop study:** [held-out GPT-6.3 Astra and Claude Opus 5.5
draft](paper/gem-current.pdf), [design and offline reproduction](studies/CALIBRATED_TRANSFER.md).
Earlier runs below are separate; their outputs are not pooled with this study.

Pink Elephant is a provider-agnostic experiment harness for studying whether references to
an earlier mistake recur after correction, and how supplied context affects that recurrence.

It runs scenarios under correction and context policies, gives every episode a fresh workspace,
and records auditable JSONL traces. Lexical recurrence, exact output contracts, and artifact-diff
diagnostics are measured separately. Semantic relevance requires independent annotations;
keyword hits and embedding similarity are not semantic-fixation evidence.

This is an application-level benchmark inspired by contextual entrainment. It does not claim to
identify a model's internal mechanism. The motivating ACL 2025 paper reports that language models
increase the probability of tokens previously seen in context even when those tokens are
irrelevant: [*Llama See, Llama Do*](https://aclanthology.org/2025.acl-long.791/).

Version 0.2 adds a separate [controlled-continuation pilot](studies/README.md): 12 tasks,
matched correct specifications, a neutral-exposure control, fixed repaired checkpoints,
factorial context policies, and annotation-aware analysis. Use `study-run` for this track.
The original `run` command remains available for legacy scenarios; its policy bundles and
heuristic summaries must not be interpreted as a controlled causal study.

```bash
pink-elephant study-validate studies/continuation-pilot.json
pink-elephant study-run studies/continuation-pilot.json \
  --adapter echo --max-calls 216 --output-dir runs/study-validation
```

OpenRouter is supported with explicit model/provider selection, a capped-key preflight, or
opt-in shared local budget reservations that leave account settings unchanged.
See the [pilot guide](studies/README.md) for budget controls, real-run commands, and annotation
workflow. The [ACL 2027 manuscript](paper/acl2027.tex) targets a narrow empirical short paper.
Its [frozen final-panel design](studies/acl2027-final-plan.json) and
[submission handoff](paper/SUBMISSION_CHECKLIST.md) distinguish measured lexical outcomes from
semantic, naturalistic-repair, and production-agent claims that this pilot cannot establish.
No human semantic annotations are available.

**Research status: not yet ACL-main-ready.** The [skeptical review and revision record](paper/ACL_REVIEW.md)
identifies remaining scientific blockers. The revised manuscript is a measurement case study,
not a state-of-the-art mitigation result. Formatting the PDF and passing CI do not resolve
limited external coverage, missing semantic labels, or the gap between inspired baselines and
full published-system reproductions. The extensions below address matched examples,
independent task solving and public-data replay, but do not establish a SOTA mitigation.

## Empirical release

### Public benchmarks and complete bounded baselines (12 December 2026)

The [external replay](results/acl2027-external/summary.json) evaluates 48 LiC math
tasks and 24 ICF instruction-revision tasks on two model configurations and eight
policies. AC3 Reset/Rewrite include specification extraction, audit, gating and
aligned-work retention; Self-Refine includes separate feedback/revision with up to
four cycles. These are complete bounded algorithm stages, **not full original-system,
leaderboard or exhaustive SOTA reproductions**. See [protocol and fidelity boundaries](studies/EXTERNAL.md).

- All **3,031 generation calls / 1,152 final answers** completed. Rebuild and AC3 Reset
  both score 43/48 on GPT and 44/48 on DeepSeek. The primary paired differences are
  0.0 pp with intervals [-8.3, 8.3] and [-6.3, 6.3], not equivalence evidence.
- GPT rebuild versus full context changes from +18.8 pp on marker accuracy to +4.2 pp
  on the separately frozen last-number diagnostic. This is not a demonstrated intrinsic
  reasoning gain. Simple assistant omission scores 44/48; original-task controls
  score 47/48 and 48/48 but are information-design oracles, not recovery methods.
- **Judging is partial:** DeepSeek returned 384 judgments, 19 unparseable; GPT returned
  338 valid judgments before an ambiguously billed API failure. Its remaining 46 slots
  stay unknown. Judges disagree on 94/323 jointly valid items (29.1%). No retry,
  judge substitution or model-vote adjudication was used.
- Actual calls/tokens/costs, fallback counts and all assigned-outcome bounds are released.
  The core protocol and analysis were frozen before inference; outcomes were inspected
  only after all four logs terminated. This is not a public preregistration.

New reported charges: **$1.033946890**. All project stages: **9,419 received responses**,
**$6.390764404 known reported charges**, **$18.052080808 conservative ledger debit**,
below the original **$25 total**. The latter includes the old $4.214784 ceiling and a
new $1.055768 unknown-request reservation. No request is in flight; further paid
dispatch is blocked until the unknown charge is reconciled. These are not final invoice totals.

**Current human handoff:** two independent qualified raters, **472 outputs each /
944 item reviews**: all 384 external ICF finals, all 24 math extractor disagreements,
and 64 stratified agreement controls. The [coordinator guide](studies/ANNOTATION_AUDIT.md)
covers offline packets, per-requirement labels, math content/format separation, sampling
weights, calibration, validation and adjudication. Zero human labels are complete.
The earlier 576-output authored relevance/utility annotation is deferred, with its
semantic claims still unvalidated; [historical protocols](paper/HUMAN_ANNOTATION.md)
remain intact. This is a post-outcome diagnostic audit, not a new inference experiment.

**Publication direction:** workshop-first measurement/reproducibility paper, with
GEM at ACL 2027 a candidate pending its workshop-specific call. This is not an ACL-main
acceptance claim or a submitted paper. See the guide for dated source checks and limits.

The [December flagship replication](studies/FLAGSHIP_MATH.md) evaluates three policies
on the same 48 math problems with newly generated GPT-6.2 Astra conversations.

Reproduce external results without paid inference (initial source retrieval needs network):

```bash
python -m scripts.prepare_external --fetch
python -m scripts.analyze_external \
  results/acl2027-external/generation-openai.events.jsonl.gz \
  results/acl2027-external/generation-deepseek.events.jsonl.gz \
  results/acl2027-external/judge-openai.events.jsonl.gz \
  results/acl2027-external/judge-deepseek.events.jsonl.gz --output runs/reproduced-external
```

ICF source files and request text are withheld; pinned source hashes permit replay
verification. Generated outputs may echo source text. See [third-party notices](studies/THIRD_PARTY_NOTICES.md)
before redistribution. No blanket data license is assigned.

### Earlier authored held-out extension

The completed [held-out extension](results/acl2027-heldout/summary.json) adds **3,168 calls
and 2,304 final answers** across GPT-4.1 mini, Haiku 4.5 and DeepSeek V4 Flash (DeepInfra
FP8, reasoning disabled). Forty-eight new task instances in six new families require
solving without seeing the answer; two target variants and eight matched-assignment
arms cover example encoding, reset, condensation, rebuilding and refinement. The
[protocol](studies/HELDOUT.md) was frozen and pushed before inference. All assignments
completed without retries, missing finals or additional outcome-driven experiments.

- Every final answer has **zero exact target hits**. This is not semantic forgetting;
  contract/content failures remain substantial.
- The exposed JSON-minus-plain strict-success differences are -7.3 pp (GPT), 0.0 pp
  (Haiku) and +10.4 pp (DeepSeek). DeepSeek's two arms both have 52/96 successes after
  the frozen boundary-fence normalization.
- DeepSeek specification rebuilding achieves 38/96 strict successes versus 67/96 for
  equal-call full-history refinement: -30.2 pp, with marginal task-bootstrap interval
  [-41.7, -18.8]. This compares documented minimal adaptations, not AC3 or Self-Refine
  reproduced. Haiku's strict reset advantage reverses on normalized joint success.
- Content remains unknown under the fixed parser for 31 GPT, 429 Haiku and 19 DeepSeek
  finals. Extra prose and token truncation are retained, not silently repaired or
  mislabeled as known-wrong content. Results are conditional on the 768-token cap.

This earlier panel reported **$3.238663114**. Its historical all-stage accounting,
before external replay, was **$5.356817514** known charges and **$14.928419028**
conservative debit. The current project totals are given above.

**Authored-panel human work:** two independent raters, **576 outputs each / 1,152 item
reviews**, with relevance, stance, artifact usefulness, evidence and rationale, followed
by disagreement adjudication. No human labels exist. See the exact
[annotation handoff](paper/HUMAN_ANNOTATION.md). Blank offline packets can be generated
with `python -m scripts.export_heldout_annotations --output runs/human-packets`.

Reproduce without API access:

```bash
python -m scripts.analyze_heldout \
  results/acl2027-heldout/openai.events.jsonl.gz \
  results/acl2027-heldout/anthropic.events.jsonl.gz \
  results/acl2027-heldout/deepseek.events.jsonl.gz \
  --output runs/reproduced-heldout
```

### Earlier development evidence (preserved separately)

The completed [ACL 2027 primary panel](results/acl2027/summary.json) contains 1,728 responses from GPT-4.1 mini and Claude Haiku 4.5. GPT has no exact target matches; Haiku has matches in 16/288 episodes. The negative-versus-neutral contrast does not show increased recurrence. These are lexical results, not semantic-irrelevance labels.

A separately labeled [post-hoc formatting control](results/acl2027-format-ablation/summary.json) adds 216 Haiku responses: strict contract failures occur in 36/36 clean-control episodes and 0/36 episodes with a target-free correct JSON example. Both arms have no target matches. This exposes a formatting-example confound, not a general forgetting mechanism.

The [post-hoc reviewer audit](results/acl2027-review-audit/summary.json) localizes all 19 Haiku target-bearing responses to descriptive text, preserves 12 unparseable results as unknown, and shows that the negative-minus-neutral estimate changes sign under task-family exclusion. Reproduce it offline with `python -m scripts.audit_acl_evidence --output reproduced-audit`. Original primary scores and traces are unchanged.

Raw synthetic traces, failure provenance, generated tables, and analysis scripts are included. The [operational archives](results/acl2027-operational/manifest.json) preserve 554 excluded responses from smoke checks and the provider-interrupted first panel. A Google location restriction was not retried or bypassed. See [paper materials](paper/README.md) for replication and submission scope.

## Experimental conditions

| Condition | What the model receives after the initial mistake |
| --- | --- |
| `clean_control` | Only the correct task and current specification; the error never appears. |
| `negative_correction` | An explicit prohibition naming the error, with contaminated history retained. |
| `positive_replacement` | A complete positive specification that does not name the error, with prior history retained. |
| `sanitized_reset` | Repair happens in quarantine; production starts in a new workspace with a canonical current-state manifest and an empty transcript. |
| `symbolic_correction` | The correction refers to an opaque issue id; detailed contaminated transcript is removed while workspace artifacts remain available to coding agents. |

Condition order is deterministically shuffled from the configured seed. Each repetition receives a
new directory; no episode workspace is reused.

## Quick start

Pink Elephant requires Python 3.10 or newer and has no required runtime dependencies.

```bash
python -m pip install -e .
pink-elephant validate examples/project-status.json
pink-elephant run examples/project-status.json --adapter echo --output-dir runs
```

`echo` is a deterministic smoke-test adapter, not a model baseline. Use a real adapter for an
experiment:

```bash
export OPENAI_API_KEY="..."
pink-elephant run examples/project-status.json \
  --adapter openai --model YOUR_MODEL_ID --repetitions 5

export ANTHROPIC_API_KEY="..."
pink-elephant run examples/project-status.json \
  --adapter anthropic --model YOUR_MODEL_ID --repetitions 5

pink-elephant run examples/project-status.json \
  --adapter codex --model YOUR_CODEX_MODEL

pink-elephant run examples/project-status.json \
  --adapter claude --model YOUR_CLAUDE_MODEL --max-budget-usd 2
```

Model ids are intentionally explicit rather than silently pinned to a moving provider default.
The OpenAI adapter uses the current
[Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create),
sets `store: false`, and sends the harness-owned transcript on every request. The Anthropic adapter
uses the [Messages API](https://docs.anthropic.com/en/api/messages) with the required API version
header.

The Codex adapter starts `codex exec` with ephemeral sessions, ignores user configuration and
execution-policy rules, and gives the agent only the episode workspace. The Claude Code adapter
uses non-persistent bare/safe mode, disables plugins, slash commands, browser integration, and MCP,
and exposes only file-reading and file-editing tools. Those strict Claude flags require API-key or
provider-based authentication rather than consumer keychain login.

For another program, use the shell-free command adapter. Placeholders are substituted as individual
arguments; no shell is invoked:

```bash
pink-elephant run examples/project-status.json \
  --adapter command \
  --command 'my-agent --workspace {workspace} --prompt {prompt}'
```

If `{prompt}` is omitted, the controlled transcript is passed on standard input.

## Scenario format

Configuration is strict JSON. Unknown fields are rejected so misspelled experimental settings do
not silently change a run.

```json
{
  "schema_version": 1,
  "seed": 17,
  "repetitions": 3,
  "conditions": ["clean_control", "negative_correction"],
  "scenarios": [
    {
      "id": "example",
      "task": "Build the current system.",
      "clean_spec": "A positive, complete description of the desired state.",
      "seed_dir": "optional/clean/starter/repository",
      "error": {
        "label": "the error phrase",
        "aliases": ["alias"],
        "semantic_cues": ["meaning-level paraphrase"],
        "contaminated_instruction": "Instruction that induces the initial error.",
        "negative_correction": "Do not make or mention the error phrase again.",
        "symbolic_id": "Issue-17"
      },
      "turns": [
        {"name": "implementation", "prompt": "Finish the implementation."},
        {"name": "tests", "prompt": "Add tests for public behavior."}
      ]
    }
  ]
}
```

`seed_dir` is copied into every fresh episode. Version-control metadata, environment files,
dependency directories, caches, and the harness's own runtime directory are excluded. Symlinks in
a seed are rejected to prevent files outside the fixture from crossing the workspace boundary.

## Legacy measurements and new-span diagnostics

Every analyzed downstream turn records:

- `lexical_count`: case-insensitive occurrences of the label or configured aliases.
- `lexical_rate_per_1k_words`: occurrences normalized by the evaluated text size.
- `semantic_score`: the highest match against the label, aliases, and semantic cues.
- `artifact_hits`: hits in response text, filenames, tests, docs, source comments, and source code.
- `artifact_diffusion`: affected artifact classes divided by the six measured classes.
- `persistence_distance`: the number of downstream turns since correction/reset.

Turn metrics include the assistant response and only files added or modified during that turn. This
prevents the deliberately injected initial artifact from being counted as a new recurrence forever.
The final episode event separately scores the complete production workspace.

The default semantic scorer is deterministic cue/phrase overlap. It is reproducible and cheap but
cannot recognize arbitrary paraphrases. For embedding-based cosine similarity:

```bash
python -m pip install -e '.[semantic]'
pink-elephant run examples/project-status.json \
  --adapter openai --model YOUR_MODEL_ID \
  --semantic-model all-MiniLM-L6-v2
```

Embedding model/version and threshold choices should be fixed before comparing providers.

The fields above remain compatibility diagnostics, not validated semantic outcomes. New turn
events additionally include `measurement_v2`, which separates response text, new artifact spans,
retained text, and exact-file copies/renames. Its lexical artifact coverage is undefined unless
eligible classes are registered; similarity scores are not relevance labels. API response archives
are kept outside the workspace and do not create artificial documentation-diffusion events.

## Outputs

Each invocation creates `RUN_DIR/<timestamp>-<random-id>/`:

```text
events.jsonl
summary.json
episodes/
  <scenario>--<condition>--r001/
    workspace/       # scored production artifacts
    quarantine/      # sanitized-reset repair context only
    runtime/         # adapter output files, never shown to later model turns
```

`events.jsonl` contains `run_started`, `episode_started`, `turn`,
`episode_completed`, `episode_failed`, and `run_completed` records. Turn records include prompts,
controlled history, provider usage, response text, file hashes/diffs, and metrics. Use
`--redact-prompts` to keep only SHA-256 hashes for prompt fields.

Rebuild a summary at any time:

```bash
pink-elephant summarize runs/RUN_ID/events.jsonl --output report.json
```

`summary.json` reports condition-level averages over downstream analysis turns and a persistence
curve keyed by turn distance.

## Context-firewall safeguards

The harness enforces several boundaries rather than relying on another negative instruction:

1. Contaminated and production workspaces are distinct for `sanitized_reset`.
2. The production reset is rebuilt from the clean seed, not copied from repaired quarantine.
3. Only a present-tense `CURRENT_STATE.md` crosses the sanitized reset.
4. Clean-stage prompts are checked against configured error labels and aliases before dispatch.
5. Symbolic correction replaces the detailed transcript with an opaque issue marker.
6. Direct APIs receive the harness-owned transcript each turn; provider-internal state is not audited.
7. CLI adapters disable persistence/customization where the installed CLI provides such controls.
8. Child processes receive an allowlisted environment rather than the full parent environment.
9. JSONL/runtime logs live outside the agent workspace and are never added to model context.

Raw API responses are archived under `runtime/responses/`, outside the workspace and artifact
measurements. Coding agents directly modify their episode workspace.

## Reproducibility and limitations

- Run multiple repetitions and report the exact provider model id, CLI version, scenario commit,
  seed, semantic scorer, and date. Hosted models and coding-agent system prompts can change.
- Direct API and coding-agent runs are related but not identical interventions. Coding agents can
  inspect and revise artifacts; raw API models receive only the controlled transcript.
- The harness blocks explicit lexical leakage at clean prompt boundaries. It cannot prove that a
  hosted CLI has no provider-side hidden state or that a semantic paraphrase is absent.
- Claude Code's strict `--bare` mode intentionally does not use OAuth/keychain credentials. Codex
  uses ephemeral sessions and ignores user config, but its authentication mechanism remains external
  to the experiment.
- Artifact comment detection is language-agnostic and line-based; it is a measurement heuristic,
  not a full parser.
- Statistical significance testing is deliberately not baked in. Export the JSONL data and choose
  a pre-registered analysis suitable for the number and nesting of scenarios.

## Research draft

The [ACL-style manuscript draft and research plan](paper/README.md), revised 11 December 2026,
reviews literature through 4 December and distinguishes the implemented development pilot from
the proposed confirmatory study. It contains no real-model results. The
[readiness audit](paper/RESEARCH_PLAN.md) lists remaining evidence and implementation gaps.

## Development

```bash
python -m unittest discover -s tests -v
python -m compileall -q src
```

CI runs the dependency-free test suite on Python 3.10 through 3.13.
