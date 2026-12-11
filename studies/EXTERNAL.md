# External benchmark replay: frozen before inference

This extension uses public task data, not newly authored tasks. It runs complete
bounded inference-time algorithms, **not full-paper or leaderboard reproductions**.
It does not turn the earlier two-call shortcuts into retrospectively valid AC3 or
Self-Refine results. There is no claim that these are all current SOTA systems.

## Execution status (12 December 2026)

All 3,031 generation calls / 1,152 final answers completed. The two judge panels
returned 384 DeepSeek and 338 GPT responses; GPT's next request failed with unknown
cost, leaving 46 assigned slots unknown. DeepSeek has 19 unparseable judgments.
The frozen no-retry/unknown-charge stop policy was honored; no replacement judge or
outcome-selected extension ran. The sections below preserve the pre-inference plan,
including its intended 768 judge calls, rather than rewriting the plan as completed.

All four logs are terminal and replay under the frozen analyzer. New reported charges
are $1.033946890; all-stage known charges $6.390764404; conservative debit
$18.052080808, including both ambiguous-request amounts, below the original $25.
No request is in flight, and unknown accounting still blocks further paid dispatch.
The paper reports null/endpoint-sensitive math comparisons, incomplete judging and
independent human validation as outstanding, not a full SOTA or forgetting result.

## Fixed sampling and history

- 48 of 103 Lost in Conversation (LiC) math tasks; original GSM8K-derived questions,
  gold numeric answers and user shards from the official pinned repository.
- 24 ICF-Bench subtask-revision records. The source has 355 records, including cached
  model answers and judgments. A strict field allowlist discards every cached output.
  Eligibility is based only on combined user-input length <=12,000 UTF-8 bytes;
  exact exclusions and selected IDs are frozen in `acl2027-external-plan.json`.
- Sampling seed 20261212, applied independently to lexicographically sorted eligible
  IDs. No selection by old or new model success. Publicly known benchmark data are
  not claimed absent from model pretraining or development.
- Every model generates its own common conversation prefix, shared across all arms.
  LiC uses raw shards in source order, without an LLM user simulator or difficulty
  filtering. ICF generates one answer to the old instruction, then presents the new
  instruction. Upstream `answer.py` reads `insert_conv`, which is absent in this
  source file; its separate `conversation` field is therefore not inserted here.
  This is a two-turn revision setting, not long-context ICF coverage.
  We present raw old/new instructions with a grammatical helpful-assistant system
  message, rather than copying the upstream generation wrapper and its typos.
- No gold or rubric appears in generation. Every policy has a fresh client history
  and workspace. Prefix replay is deliberate; there is no cross-task state/memory.

## Eight policies and fidelity boundaries

| Policy | Algorithm actually executed | Calls after common prefix |
| --- | --- | --- |
| Full context | Answer from complete history; also the common Self-Refine initial sample | 1 |
| Assistant omission | Retain every user message, discard assistant messages | 1 |
| Original task | Original fully specified LiC question / current ICF instruction only | 1 |
| Specification rebuild | User-only specification extraction, fresh solve with spec and latest user message | 2 |
| Faithful summary | Full-history condensation retaining attribution/status, fresh solve with summary and latest user message | 2 |
| AC3 Reset | User-only specification, full-history audit, issue gate, deterministic spec + aligned-work context, final solve | 3 |
| AC3 Rewrite | Same analysis/gate, learned rewrite if issues exist, final solve | 3–4 |
| Self-Refine | Initial answer, separate actionable feedback and revision with accumulated history, at most four cycles; exact no-change sentinel stops early | 2–9 including shared initial |

AC3 templates adapt Appendix C Prompts 1, 2 and 4 from [Ho et al.](https://arxiv.org/html/2611.00518v1)
(CC BY 4.0). Changes are typography, placeholder names and omission of empty optional
memory. The reset serialization is an independent implementation of Section 3.2;
an official implementation/template was not linked in the inspected paper. Complete
Reset/Rewrite final-turn stages and gating are present. Optional cross-task memory,
the Gated-Reset turn-floor/cap variant and end-to-end intervention at every earlier
turn are not evaluated. Invalid analysis tags cause a logged full-context fallback,
never a paid retry or substitution of a summary as the final answer.

Self-Refine implements the complete general feedback–revision loop from Algorithm 1
of [Madaan et al.](https://proceedings.neurips.cc/paper_files/paper/2023/hash/91edff07232fb1b55a505a9e9f6c0ff3-Abstract-Conference.html),
not merely a recheck. Its feedback and revision prompts are new, zero-shot prompts
suited to these conversational tasks. This is **not** the original GSM8K PAL/Codex
few-shot implementation: inspection of official repository commit
`9a206d41e5d2d0c241bb441f41eeadb945afaa55` shows that its math implementation combines
feedback and replacement Python code in one call. We do not execute generated code,
use Codex-era engines, copy those demonstrations, or reproduce its published scores.
Four cycles are a frozen resource limit, not a claim of convergence.

Original-task control is an information-design oracle, not a deployable recovery
method. Calls, source information and actual tokens differ across complete methods.
Costs include prefix generation separately and charge Self-Refine's shared initial
answer when reporting its standalone cost. There is no test-label-based best-answer
selection. A model saying its own wrong answer is correct still stops refinement.

## Models, scoring, and budget

GPT-4.1 mini (OpenAI) and DeepSeek V4 Flash (DeepInfra FP8, reasoning disabled) use
temperature 0.2 and 2,048 output tokens per call. They are economical configurations,
not a frontier survey. Provider/model aliases and finish reasons are recorded.

LiC primary accuracy requires the last standalone `ANSWER: <number>` marker to match
the source numeric gold; comma/decimal normalization is fixed. Last numeric token
accuracy is a separate diagnostic, not a post-hoc replacement. This is not LiC's
original LLM extraction pipeline. Prefixes are not selected for baseline failure.

Both model configurations independently judge all 384 ICF finals (768 judge calls),
without model/condition IDs in the prompt. They assess preservation of common
subtasks, retention of obsolete subtasks and fulfillment of new subtasks. Success
requires common=true, obsolete=false, current=true, matching the source's Boolean
combination. Unlike the source's multi-turn judge, ours assesses only the final
answer, not joint correctness of the old and new answers. We do not report its
conditional forgetting ratio or claim official ICF scores. Judge prompts are
independently authored. These model labels are **not human annotation**; report both
judges separately and their disagreement, without majority-vote adjudication.
Malformed judge output remains unknown. Rater metadata blinding cannot hide textual
clues to intervention or model origin.
The all-obsolete Boolean conjunction permits partial retention of obsolete subtasks;
it is not a guarantee that every obsolete requirement is suppressed. Separate human
validation should additionally label any-obsolete retention.

Primary contrast: rebuild minus AC3 Reset math marker accuracy, separately by model.
Secondary contrasts include rewrite, refinement, summary and full context; no
cross-benchmark pooled score. Paired task bootstrap: 10,000 draws, seed 17, marginal
exploratory intervals, no multiplicity-adjusted significance or equivalence claims.
The shared statistics helper retains a generic method-label string mentioning two
targets and family stratification. External rows instead have one case per task and
one family per benchmark; the recorded task differences and actual resampling use
48 math or 24 revision tasks, with no target averaging or cross-benchmark pooling.
All assigned items count; missing outcomes remain unknown with bounds. One generated
prefix and one sample per cell do not measure rollout or generation variance.

The original shared $25 ledger starts this extension at conservative debit
$14.928419028. Request-enforced caps are tightened to $0.50/M input and $2/M output,
with zero per-request fee. Reservations still double the **full model context**
cost plus output cap, not estimated prompt tokens. Unknown costs stop new dispatch;
no paid retries, provider fallback or account-setting changes. A planning estimate
of 2,000 input/500 output tokens per call suggests roughly $3–4 reported extension
cost before caching, but this is not a guarantee; reservation checks enforce the
actual total. All four logs (two generation and two judge) must terminate before
behavioral analysis. A partial panel must be reported as partial, never expanded
selectively after inspection.

## Sources and reproducibility

Official repositories are pinned by commit and source-file SHA-256 in the plan.
LiC is MIT licensed; preserve its notice when redistributing source excerpts. No
license file was found in ICF-Bench. Its raw input data and source prompts are not
vendored or included in public request logs. Public records retain IDs, hashes,
generated outputs, API metadata and scores. Re-fetch the pinned source to reconstruct
and verify request hashes; respect upstream rights. No upstream API/authentication
code is executed. Its private enterprise endpoint is not used.

```bash
python -m scripts.prepare_external --fetch
python -m scripts.analyze_external \
  results/acl2027-external/generation-openai.events.jsonl.gz \
  results/acl2027-external/generation-deepseek.events.jsonl.gz \
  results/acl2027-external/judge-openai.events.jsonl.gz \
  results/acl2027-external/judge-deepseek.events.jsonl.gz --output new-external-analysis
```

To run inference, first inspect the frozen plan and funding/ledger state. Reproduction
must use its own explicitly approved budget, not silently reset this project's ledger.
`scripts.run_external` checks frozen code hashes before dispatch. The current extension
does not authorize further spend after the panel or a new $25 budget.
