# Flagship math extension (12 December 2026)

This tests transfer of an existing scoring observation to one additional model.
It is not a new task split or a claim about all frontier models. The prior eight-policy
panel informed this design. The flagship runner was committed before its first call
(6f8fe9f); this is not a public preregistration.

The frame is exactly the 48 previously sampled LiC math items. GPT-6.2 Astra,
OpenAI route via OpenRouter, generated its own incremental conversation prefix
for each task. Three final-turn policies share that prefix: full history,
user-only specification rebuild, and the existing bounded AC3 Reset adaptation.
Task order is shuffled with seed 17; policy order is shuffled by source ID.
There is one output per cell. No new judge, difficulty filtering, or paid retry.

Temperature is provider default; reasoning effort is low. Prefix, preparation and
final caps are 512, 768 and 1,536 output tokens respectively. These are not the
historical model settings, so this is a matched *within-model* policy test, not
an isolated causal effect of model generation. All stages have explicit routing,
price caps, per-request reservations and a shared additional $50 ledger. The
original $25 ledger and its unresolved reservation are not modified. Raw request
hashes include the exact payload; the released archive omits provider request IDs.

Primary quantity: for each task, compute rebuild minus full-history success under
the marker rule and subtract that contrast under last-number scoring. Average the
48 paired differences. A positive difference means the strict scorer favored
rebuilding more. Secondary comparison: rebuild versus AC3 Reset. Intervals are
paired percentile bootstraps over tasks (10,000 draws, seed 17). A degenerate interval
from identical observed differences is descriptive, not evidence of population
equivalence. This panel supplies no new human judgments.

All 504 requests settled ($2.93521); none ended at a token cap. Marker / last-number
correct counts were 44/44 for full history, 39/39 for rebuild and 41/42 for AC3 Reset
(each out of 48). Neither extractor disagreed with the other on any full or rebuild
final. The primary interaction was zero on each task. See the [machine-readable
counts and paired intervals](../results/flagship-math-20261212/summary.json).

Reproduce from the repo root with the pinned source cache and installed package:

    python -m scripts.analyze_flagship_math results/flagship-math-20261212/events.jsonl.gz

This verifies model/provider identity, task allocations, all prompt hashes and
policy returns for a complete panel, both frozen math scores, fallback metadata
and paired contrasts. It does not consult an API.

Separate local feasibility pilot: four fixed randomly sampled math tasks, greedy
decoding, 512 output tokens, thinking disabled in the chat-template request, using
the cached MLX 4-bit Qwen3.8-27B snapshot b935172e4bb5dcd0543774a34748fb92422e3027.
It used historical GPT-4.1 mini prefixes, not newly generated Qwen prefixes.
Full context scored 3/4 and assistant-turn omission 2/4 under both extractors.
These eight outputs incur no API charge. They are not a direct replication of the
rebuild-versus-full comparison and should not be pooled with the flagship result.
The [local pilot trace](../results/local-math-pilot-20261212.jsonl.gz) is separate
from the flagship release.
