# Related work and positioning

Checked through **11 December 2026** (original review 4 December; targeted update below). This is a targeted research review, not an exhaustive systematic search. Primary sources were searched around contextual entrainment, correction, negative constraints, error persistence, agent memory, context pollution, and artifact propagation. Venue labels below distinguish proceedings papers from preprints; an under-review claim is not treated as acceptance.

## 11 December update

### Public-data baseline fidelity (frozen before external inference)

The later external replay samples 48 LiC math tasks and 24 ICF subtask-revision
tasks from pinned official sources, rather than inventing more evaluation fixtures.
It adds AC3 Reset/Rewrite's specification extraction, full-history audit, issue gate,
aligned-work retention and final solve, plus Self-Refine's separate feedback/revision
loop with a four-cycle cap. Eight policies share generated histories and assignments
across two economical configurations. This is a common local protocol, not a
comparison to published leaderboard numbers or an exhaustive SOTA suite.

The AC3 paper's Methods 3.1–3.2, Algorithm 1 and Appendix C prompts were inspected.
The exact reset serialization and official code were not linked in the inspected
paper, so reset serialization is independently implemented. Optional cross-task
memory, the separate Gated-Reset variant and interventions at earlier turns are
outside this replay. Self-Refine's official math code at commit `9a206d4` uses
few-shot Codex/PAL and combines feedback with replacement Python in one call; this
replay instead uses newly authored zero-shot prompts for the paper's general
Algorithm 1, without executing generated code. Full algorithmic stages must not be
confused with exact original-system or published-score reproduction.

The official LiC repository at `c865793` and ICF repository at `ac81499` were inspected
for source fields, runners and scoring. Our raw LiC shard replay omits its simulator
and difficulty-selection protocol, and uses a frozen numeric marker extractor.
ICF's missing `insert_conv` field means this subset is two-turn revision, not a
long-context benchmark run. Our final-answer-only dual-model judging differs from
its joint old/new scoring and conditional forgetting ratio; partial obsolete-task
retention can pass its all-obsolete Boolean conjunction. Independent human
any-obsolete labels are therefore required. See [the exact protocol](../studies/EXTERNAL.md)
and [source notices](../studies/THIRD_PARTY_NOTICES.md).

DPF training, AloLab optimization, schema-enforced/decoupled generation, current
frontier-model coverage and complete original benchmark suites remain absent.
None can be claimed to have been compared merely because the paper cites them.

### Earlier authored held-out baseline implementation map

The budget-constrained extension freezes a common 48-task/96-case suite before new
inference. It compares full context, reset, faithful condensation, user-only
specification rebuilding, and full-history refinement. The last three use two calls
with equal output caps; their actual tokens, dollars and information differ. A
clean/exposed × plain/JSON example factorial matches the example's facts and roles,
not token length or presence/absence.

- **AC3-inspired reconstruction:** the source's user-only specification extraction
  motivates the rebuilding prompt. AC3's analyzer, retention of aligned assistant
  outputs and gating are omitted. This is a minimal adaptation, not AC3 reproduced.
- **Faithful condensation:** a competing two-call context-compression baseline that
  retains assertions and their attribution/status rather than silently adjudicating
  them. The final solver sees only that generated context and a shared example.
- **Self-Refine-inspired recheck:** a second solve/check call retains full history
  and the draft. It does not implement the published separate feedback/refinement
  procedure or repeated iterations. Call it generic refinement, not Self-Refine's
  published system performance.
- **Absent from that authored panel:** DPF training, AloLab optimization, schema enforcement,
  decoupled generation, original AC3/Self-Refine pipelines and external benchmark
  transfer. The manuscript's ten-work comparison must retain these distinctions.

The relevant primary sources are [AC3](https://arxiv.org/html/2611.00518v1) and
[Self-Refine](https://proceedings.neurips.cc/paper_files/paper/2023/hash/91edff07232fb1b55a505a9e9f6c0ff3-Abstract-Conference.html).
AC3's selected specification-construction and comparator sections were inspected
when defining the adaptation. A subsequent fidelity check of Self-Refine's Algorithm
1 and generic-feedback ablation confirms that our two-call recheck omits the separate
feedback-generation step; the published method must not be used as its result label.
No cross-paper score ranking is valid without a common
protocol. The earlier review below describes the pre-extension state.

### Skeptical-review extension: the missing structured-output literature

The earlier search was too concentrated on persistence/forgetting. It missed work directly overlapping the eventual formatting result. The review now checks primary records and selected methods/results sections for the following:

- [Schall and de Melo, The Hidden Cost of Structure](https://aclanthology.org/2025.ranlp-1.124/), RANLP 2025: evaluates structural constraints and demonstrations across 11 models. Our example benefit is not novel on its own.
- [Galeone et al., When Correct Isn't Usable](https://arxiv.org/abs/2605.02363), May 2026 preprint: separates correctness from output compliance and evaluates a prompt optimizer on disjoint splits. Our study neither matches that scale nor compares against the optimizer.
- [Lee et al., The Format Tax](https://proceedings.colm.cc/paper_files/paper/2026/file/ccf4d038975434f974374fcc18119e4d-Paper-Conference.pdf), COLM 2026: studies requesting versus enforcing structure and decoupled generation. Its reasoning-cost endpoint is different from our supplied-answer preservation task.
- [Geng et al., JSONSchemaBench](https://arxiv.org/abs/2501.10868v3), version 3 metadata/abstract: 10,000 schemas and six constrained-decoding frameworks. A two-key wrapper is not comparable coverage. No proceedings status is inferred from this arXiv record.

For ICF-Bench, Attentional White Bear, AC3, and source revocation, the skeptical-review pass additionally checked selected primary methods/results sections, beyond the earlier abstract-only checks where applicable. ICF-Bench's main table includes 11 models; our two economical configurations are not a current frontier-model survey. That earlier comparison was qualitative; the external replay above adds bounded algorithm comparisons under a changed protocol, not commensurate published-system scores. See the manuscript comparison appendix and [review gates](ACL_REVIEW.md); do not describe citations alone as a SOTA evaluation.

The bullets below preserve the scope of the earlier update, before this deeper review.

- [Xu et al., LLM Memory After Source Revocation](https://arxiv.org/abs/2612.12564), submitted 8 December 2026; the primary record states acceptance at TrustAI-BD 2026 at IEEE BigData. Its abstract describes human-labeled persistence and useful-content losses after memory transformations, followed by recovery over stored dependencies. This is a closer setting for genuine generated-note transfer than our authored-note fixture. Only the primary abstract/metadata were inspected in this update; do not infer detailed experimental properties beyond them.
- [Qian et al., Do LLMs Forget What They Should?](https://proceedings.iclr.cc/paper_files/paper/2026/hash/b13d00a62d438856cfe6fbd13b6b2cb8-Abstract-Conference.html), ICLR 2026 proceedings. ICF-Bench studies selective forgetting across 2,000 annotated multi-turn dialogues. Our small fixed-checkpoint study is not a substitute for that broader benchmark. Primary abstract and author record checked.
- [Takashiro et al., Answer When Needed, Forget When Not](https://aclanthology.org/2025.findings-acl.1276/), Findings of ACL 2025. The paper fine-tunes models for contextual knowledge withholding and distinguishes output behavior from retained internal information. Primary abstract and bibliographic record checked.

The ACL 2027 manuscript consequently focuses on observable lexical recurrence and exact output contracts. It does not claim to introduce forgetting, establish semantic irrelevance, or demonstrate cross-artifact causal transmission.

## Bottom line

The broad observation that unwanted concepts or errors persist after correction is already well covered. A context firewall, reset, semantic-similarity metric, or five-condition wrapper is not by itself a strong novelty claim.

The most defensible research question is narrower:

> After a common, independently verified functional repair, do correction representations and genuinely generated artifacts cause task-unnecessary semantic references in later work, under matched task information and measured utility?

This remains a proposed broader contribution. The controlled-text pilot cannot establish this effect even when real-model lexical results are available: independent relevance judgments and genuine artifact handoffs are different evidence requirements.

## Closest recent work

| Work and verified status | What overlaps | Consequence for our study |
| --- | --- | --- |
| [Ho et al., Agentic Context Management for Multi-Turn Human-AI Conversations](https://arxiv.org/abs/2611.00518), preprint, 31 October 2026 | AC3 extracts user-derived specifications, audits assistant material, and rebuilds context. Full text inspected. | Canonical-state reset is not new. Compare task-preserving reconstruction policies; test residual framing after repair. |
| [Wang, Panaganti & Zhou, More Memory, Worse Agents](https://arxiv.org/abs/2610.27406), preprint, 19 October 2026 | Error reproduction and anti-persistence; distinguishes reuse from regeneration. Full text inspected. | Do not claim first persistence after deletion. Randomized artifact exposure is stronger than a provenance association. |
| [Wang, Persistent Semantic Entities in Tool-Augmented LLM Systems](https://proceedings.mlr.press/v306/wang26gf.html), ICML 2026 | Cross-boundary semantic persistence and context-isolated checks; corrective mentions can fool keyword metrics. Proceedings verified; arXiv full text inspected. | Cross-agent persistence and isolated verifiers already exist. Use relevance-sensitive labels and fixed functional state. |
| [Ramnauth & Scassellati, The Attentional White Bear](https://aclanthology.org/2026.emnlp-main.1609/), EMNLP 2026 main | Persistent but attenuated internal concept recoverability and context-dependent semantic leakage despite lexical avoidance. Final PDF inspected. | Do not describe this as merely an under-review preprint. Embedding similarity is not a new finding or proof of functional failure. |
| [Cheng et al., Contextual Drag](https://arxiv.org/abs/2602.04288), 2026 preprint | Incorrect drafts affect reasoning despite error signals; includes post-hoc successful self-verification analyses. Full text inspected. | “It knows it was wrong” is not new. Distinguish recognition from a common verified repair, and avoid treatment-dependent success selection. |
| [Rana, Semantic Gravity Wells](https://arxiv.org/abs/2601.08070v2), preprint revised 25 November 2026 | Distinguishes insufficient suppression from genuine probability-increasing priming under base-rate controls. Full text inspected. | A post-correction mention is not automatically backfire. Include neutral target-matched exposure and clean base rates. |

## Other relevant baselines and foundations

| Work and verified status | Why it belongs |
| --- | --- |
| [Niu et al., Llama See, Llama Do](https://aclanthology.org/2025.acl-long.791/), ACL 2025 long | Mechanistic contextual entrainment and distraction. Motivates context-exposure controls, but does not establish the mechanism of this proposed workflow effect. Full text inspected. |
| [Castricato et al., Suppressing Pink Elephants with Direct Principle Feedback](https://arxiv.org/abs/2402.07896), 2024 preprint | The Pink Elephant name and topic-avoidance problem already exist; trains suppression via critique/revision preference feedback. Distinguish inference-time evaluation from training. Full text inspected. |
| [Mann et al., Don't Think of the White Bear](https://arxiv.org/abs/2511.12381), November 2025 preprint | Ironic negation under cognitive load, distractor variation, polarity and mechanistic analyses. Turn distance alone is not novel. Full text inspected. |
| [Liu & Ding, What to Admit and How to Present](https://arxiv.org/abs/2610.11188), October 2026 preprint | Separates memory admission from rendering with matched content/budgets and utility trade-offs. Under review is not acceptance. Full text inspected. |
| [Fei et al., CodeDelegator](https://arxiv.org/abs/2601.14914), January 2026 preprint | Separates persistent planning from fresh coding contexts. Relevant architectural baseline for context-pollution mitigation. Method and conclusion inspected. |
| [Ha et al., MemGuard](https://aclanthology.org/2026.findings-emnlp.571/), Findings of EMNLP 2026 | Typed memory and functional boundaries during retrieval/composition. Context-provenance safeguards are not novel alone. Metadata and abstract checked; no full-text audit. |
| [Vinayaka, When Should LLM Agents Forget?](https://aclanthology.org/2026.realm-1.16/), REALM 2026 workshop | Incorrect filtering can discard query-critical information. Motivates sanitizer-error and task-utility checks. Metadata and abstract checked; no full-text audit. |
| [Laban et al., LLMs Get Lost In Multi-Turn Conversation](https://proceedings.iclr.cc/paper_files/paper/2026/hash/59f6421e64707225fdf5b28840679a07-Abstract-Conference.html), ICLR 2026 | Early assumptions and underspecification degrade multi-turn performance. Hold the full correct specification invariant. Proceedings metadata and abstract checked. |
| [Madaan et al., Self-Refine](https://proceedings.neurips.cc/paper_files/paper/2023/hash/91edff07232fb1b55a505a9e9f6c0ff3-Abstract-Conference.html), NeurIPS 2023 | Feedback can improve generation without additional training. Establishes the useful side of iterative correction. Proceedings metadata and abstract checked. |
| [Shinn et al., Reflexion](https://proceedings.neurips.cc/paper/2023/hash/1b44b878bb782e6954cd888628510e90-Abstract-Conference.html), NeurIPS 2023 | Agents retain verbal reflections to improve later decisions. Establishes why deleting all experience is an inadequate baseline. Proceedings metadata and abstract checked. |

## Claim boundaries

- Do not claim the first Pink Elephant benchmark, the first semantic persistence effect, or the first context firewall.
- Do not equate internal concept decodability with an emitted irrelevant reference.
- Do not equate a lexical match with a mistake; legitimate regression tests and requested repair histories are counterexamples.
- Do not infer artifact transmission from correlated references alone; randomize recipient exposure.
- Do not infer the effect of negation from negative versus positive prompts that differ in target count or task facts.
- Do not condition causal comparisons on a repair or correctness outcome affected by the intervention.
- Do not call the firewall deployable without distinguishing benchmark-oracle labels from ordinary task-derived decisions.

## ACL positioning

The topic is squarely about language-model behavior, contextual language use, and agent evaluation. Venue fit is not the problem. The eventual paper needs convincing empirical evidence and a contribution beyond the now-crowded suppression/context-management literature.

A useful main-paper result would identify a relevance-annotated post-repair effect, establish a causal artifact channel under matched information, and show a task-preserving mitigation across multiple task/model configurations. If the controlled effect is weak or explained by legitimate references, report that honestly and revise the claim rather than expanding the rhetoric. The current draft is not submission-ready.
