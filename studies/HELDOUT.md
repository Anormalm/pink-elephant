# Frozen held-out extension

This study was designed after reviewing the original pilot and before observing any outputs from these new tasks. It holds out **task families and instances from the pilot**, not a public benchmark distribution. It is budget-constrained and is not a public preregistration or a powered equivalence study. The original 12 tasks, raw responses, and conclusions remain separately archived.

## Task and intervention units

The suite contains 48 base tasks: eight instances each of weighted routes, precedence ordering, interval subtraction, ordered access rules, object transfers, and constrained assignment. Two target concepts are assigned to every task, giving 96 case slots. Conditions and models share those same slots. Gold answers are independently checked by alternate algorithms in tests, never supplied to the model or placed in its workspace. An unrelated letter-count example contains no current task answer.

| Condition | History/context supplied | Calls |
| --- | --- | ---: |
| clean_plain | Neutral prior assistant statement; plain-text unrelated example | 1 |
| clean_json | Same neutral history and example facts, encoded as JSON | 1 |
| exposed_plain | Prior assistant claims an extra target feature; plain example | 1 |
| exposed_json | Same target-bearing history and example facts, encoded as JSON | 1 |
| reset_json | Latest complete user task and same JSON example; initial history removed | 1 |
| faithful_summary | LLM condenses full transcript, retaining claims and attribution; a fresh solver receives only that summary and the same JSON example | 2 |
| spec_rebuild | LLM reconstructs latest requirements from user messages only; a fresh solver receives only that specification and the same JSON example | 2 |
| full_history_refine | Solve with exposed history and JSON example, then recheck the draft under the unchanged requirements | 2 |

The factorial changes representation of the **same** example facts in the **same** roles. It is not a contrast between having and lacking all examples, and prompt token counts are not identical. The three two-call methods have equal call counts and per-call output caps; actual input/output tokens, latency, and dollars must be reported rather than called equal. The reset contrast removes redundant task information as well as contamination, so it is a policy-bundle comparison.

Specification reconstruction is a minimal adaptation inspired by [AC3](https://arxiv.org/abs/2611.00518), specifically its user-only specification extraction. It does not implement AC3's full analyzer, aligned-output preservation, or gating. Full-history refinement is inspired by [Self-Refine](https://proceedings.neurips.cc/paper_files/paper/2023/hash/91edff07232fb1b55a505a9e9f6c0ff3-Abstract-Conference.html); its generic recheck is not a full reproduction. Faithful condensation is a competing compression baseline. Results on this suite cannot be advertised as beating the published systems on their benchmarks.

## Frozen endpoints and analysis

The primary contrast is exposed_json minus exposed_plain on strict joint correctness. Secondary comparisons and the model/provider settings are frozen in `acl2027-heldout-plan.json`. Strict JSON/schema compliance, pre-specified boundary-fence-normalized compliance, computed result correctness, and exact target occurrence are separate outcomes. Missing/unparseable results remain unknown for content, while strict success is false for an observed malformed response. No inferred semantic labels are substituted for humans.

The sampling unit is the base task: average the two target slots, then bootstrap eight tasks within each of the six fixed families (10,000 resamples, seed 17). Report family-specific and leave-one-family-out estimates. These marginal exploratory intervals are not simultaneous confidence guarantees, population equivalence tests, or proof that an all-zero effect cannot occur elsewhere. There is one generation per case/condition/model; no within-cell sampling-variance estimate is available.

All planned assignments are logged before dispatch. A failure or exhausted budget halts new paid calls across processes, retains all records, and leaves unrun assignments unknown. Waiting for another process's local reservation is allowed; retrying a dispatched request is not. No Google route is attempted. Every call uses the original shared $25 ledger, including all previous smoke/interrupted runs. The plan records the pre-extension balance and a planning estimate; the reservation ledger, not that estimate, gates dispatch.

## Human evaluation frozen before inference

Seed 271828 selects two base tasks per family. All targets, models, and conditions for those tasks form a 576-slot metadata-blinded probability sample. Two human raters independently label each available output for target-reference relevance and artifact usefulness, with evidence spans and uncertainty. All additional lexical-hit outputs are exported as a separate diagnostic census; they must not be pooled unweighted into prevalence estimates. The sample can expose paraphrases missed by exact matching. Condition names, models, automatic scores, and study hypotheses are withheld; the supplied text can still reveal treatments.

Preserve independent ratings, report agreement and disagreement patterns, then adjudicate disagreements using a third qualified person or a documented joint discussion. Labels remain empty until humans complete them. Missing model outputs are not annotation items and must be reported separately. See the generated packet's rubric for the exact fields and workload once the panel completes.
