# Held-out transfer: interrupted, no complete-panel effect

Protocol commit 5d4788e freezes the two OpenRouter IDs, policies, ordered-task
randomization, task hashes, scoring and paired uncertainty code, stopping rule,
and isolated $15 allocation within the earlier $50 allowance. Route price
ceilings were $8/$40 and $4/$20 per million input/output tokens respectively.
Per model, at most 650,000 billed input tokens and 107,392 output tokens
(266 × 192 + 55 × 256 + 110 × 384) were allowed. Combined at those ceilings:
$14.24352; the shared ledger also reserves in-flight costs conservatively.

The archive includes missing and truncated responses; there were no paid
retries. The 55-task allocation was not completed. No accuracy claims from
the partial panel. Ten distinct source tasks had at least one request,
leaving 45 untouched by this stage. See the [current-model report](../paper/frontier-transfer.pdf).

With the pinned source cache, from the repository root, reproduce status and
validate observed item scores (no API):

    python -m scripts.audit_frontier_transfer results/frontier-transfer-dec14/events.jsonl.gz

Keep the original events and ledger intact. An amended design would be a new
study, not a continuation pooled with the capped outputs.
