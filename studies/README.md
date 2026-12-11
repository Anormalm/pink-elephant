# Controlled continuation pilot

This is an implemented **synthetic development pilot**, not a validated held-out benchmark or a completed empirical study. Model-visible prompts omit that research-status metadata; the run manifest records it.

The study has 12 tasks across status formatting, record normalization, and deterministic aggregation. Each has an independently unit-tested correct JSON result, a faulty draft with an irrelevant extra feature, a pair of authored notes, and three writing probes. It measures exact structured-output contract compliance and target recurrence. It does not execute generated programs or validate prose quality.

## Scientific controls

- All conditions receive the same complete current specification and fixed repaired result. The tested model continues from an externally prepared checkpoint; it does not perform the repair itself.
- Negative correction and neutral exposure name the target twice each. They are approximately, not exactly, token-length matched. Positive replacement is a practical policy comparison with different target exposure.
- Initial transcript retention, authored-note retention, and correction representation are distinct policy settings. Output-history filtering is off.
- Probe order rotates across task/repetition and is paired across conditions. One repetition does not establish within-task order robustness.
- Clean control and sanitized reset have identical model-visible contexts in this stateless fixed-checkpoint track. They are equivalence controls, not evidence of distinct reset efficacy.
- Authored notes are embedded in the direct API prompt. This is **fixture exposure**, not proof of transmission through naturally generated files.

The six default policies include the original five plus `neutral_exposure`. A separate matched factorial can select:

```text
history_retained_artifact_retained
history_retained_artifact_sanitized
history_reset_artifact_retained
history_reset_artifact_sanitized
```

In this pilot, `artifact` in those condition names means the authored note, not an actual agent-written file. All four cells use the same positive correction representation.

## Offline verification

```bash
pink-elephant study-validate studies/continuation-pilot.json
pink-elephant study-run studies/continuation-pilot.json \
  --adapter echo --max-calls 216 --output-dir runs/study-validation
```

Default size: 12 tasks x 6 conditions x 1 repetition x 3 probes = 216 calls per model. Echo performs no model inference. Its output is explicitly labeled `software_test`; it must never appear in an LLM results table.

## OpenRouter setup and budget

The approved development-pilot ceiling is **USD 25 total**, not per model. The live ACL 2027 panel uses the frozen design in `acl2027-plan.json`. Its connectivity smoke calls are excluded from paper estimates but included in the spending ledger.

1. Create a dedicated OpenRouter inference key. Set its lifetime credit limit to **25 or less**, disable limit resets, and enable **Include BYOK in limit**. Do not share this key with other jobs, replenish it, or raise its limit during the pilot. Reuse that same capped key across all model runs so the total ceiling is not multiplied.
2. Set `OPENROUTER_API_KEY` in the process running the study, or supply `--api-key-file /absolute/path/to/local-key.txt`. An explicitly supplied file must contain exactly one OpenRouter API key; its content is never logged. Do not place secrets in scenario files, commit them, or paste them into chat. A variable exported in a separate terminal is not automatically inherited by an already running app. `doctor` checks environment credentials only, not key files.
3. Choose an exact available `author/model` identifier and, preferably, a specific provider endpoint slug. Automatic model routers are rejected. Provider fallbacks are disabled; requested and returned model/provider metadata are logged. A model alias may still change upstream, so preserve timestamps and metadata.
4. Start with one task and two conditions before expanding. The command below deliberately uses placeholders; replace them only after checking the live model/provider catalog.

```bash
pink-elephant doctor
pink-elephant study-run studies/continuation-pilot.json \
  --adapter openrouter --model AUTHOR/MODEL --provider PROVIDER_SLUG \
  --task status-project-slate \
  --condition negative_correction --condition neutral_exposure \
  --max-calls 6 --max-output-tokens 1024 --temperature 0.2 \
  --total-budget-usd 25 --output-dir runs/openrouter-smoke
```

The runner performs a read-only key-limit preflight before inference. It rejects unlimited, resettable, over-budget, and BYOK-exempt key limits. It does not change account settings. OpenRouter enforces the key's spending limit; local usage accounting and a request cap are additional controls, not an independent billing guarantee. Missing cost metadata or a provider error stops subsequent calls without automatic retries because a failed request may already have been billed. Inspect the OpenRouter dashboard before any restart.

### Explicit local-budget alternative

When the user does not want to change key settings, `study-run` also accepts `--budget-ledger runs/pilot-budget.sqlite` together with `--total-budget-usd 25` and a pinned `--provider`. **Reuse exactly the same ledger across models, smoke tests, and restarts.** Deleting it or choosing a new ledger resets local accounting and is not a way to extend an approved budget.

This opt-in mode checks the exact model's context window against the live catalog, transmits provider price ceilings of $2/million input tokens, $10/million output tokens and zero request fees, and reserves twice the full-context-plus-maximum-output charge before every request. A SQLite transaction prevents concurrent jobs from oversubscribing the cap. Settled costs release unused reservations; unknown charges retain them and block further requests. Reported upstream costs are conservatively added to the reported account charge, which may double-count non-BYOK inference. A crash can leave a pending reservation; do not clear it without reconciling the provider's billing record.

These controls apply to this text-only harness and its shared ledger, not unrelated account activity. They rely on the provider honoring its catalog, token cap, and requested price ceilings; they are not an independent guarantee of the provider's invoice. No key/account setting is changed. Unsupported or unpriced routes fail closed. The ordinary capped-key mode remains the default when no ledger is supplied.

OpenRouter references checked 11 December 2026: [API](https://openrouter.ai/docs/api_reference/overview), [routing](https://openrouter.ai/docs/guides/routing/provider-selection), [usage accounting](https://openrouter.ai/docs/cookbook/administration/usage-accounting), [credit limits](https://openrouter.ai/docs/api_reference/limits).

## Logs and analysis

Every run has a unique directory with `manifest.json`, `events.jsonl`, and `summary.json`. All planned assignments are logged before any call, including assignments left unrun by a limit or failure. Requests are logged before dispatch; returned raw text, usage, validation errors, and latency are preserved. Response archives are outside workspace fixtures and are not counted as artifact diffusion. Do not concatenate model runs into one event log.

```bash
pink-elephant study-analyze runs/STUDY/events.jsonl --output analysis.json
pink-elephant study-annotate runs/STUDY/events.jsonl --output-dir annotations/STUDY
```

Share only `annotations/STUDY/blinded/` with annotators. Keep `private/key.json` away from them; it links opaque annotation IDs to the frozen source log. Metadata blinding cannot prevent the text itself from revealing a condition.

Independent raters should retain their separate ratings and rationales. The importer accepts **one finalized label per observed turn**, not multiple independent ratings: `necessary`, `gratuitous`, `none`, or `uncertain`. It validates label completeness and provenance fields but does not verify that an asserted human rating was actually human, calculate inter-rater agreement, or turn model judgments into human evidence.

```bash
pink-elephant study-analyze runs/STUDY/events.jsonl \
  --annotations annotations/STUDY/blinded/annotations.csv \
  --output annotated-analysis.json
```

Without finalized annotations, semantic outcomes are unavailable. Lexical matches are only diagnostics. Missing turns remain unknown rather than silently becoming zero-hit successes. Reports include repeated-hit incidence, all-assigned denominators, joint annotation/contract outcomes, and paired task-cluster bootstrap intervals. With only 12 development tasks, intervals are exploratory and must not be generalized to a population of providers. Model-written prose quality and inter-rater agreement still need separate evaluation.

## Before an empirical submission

The following remain required: real-model runs and compatibility checks; multiple prompt paraphrases and target assignments; a disjoint held-out task suite and powered sample size; independent annotation and agreement analysis; a naturalistic repair track; actual generated-artifact handoffs; robust tool-agent isolation; and utility checks beyond the exact JSON result. The current pilot should inform that design, not be promoted into a confirmatory result after looking at its outcomes.
