# Current-model held-out study

This is a separate experiment, not a resumed or pooled interrupted run.
The old shared ledger is used for cost control only. The 10 previously touched
tasks are excluded, as are all 48 historical tasks. Published identifiers refer
to these research splits; they say nothing about model-training overlap.

Calibration used two authored six-turn problems, each generating five
intermediate answers, one specification and two final answers per model.
The cost was $0.177592. Both models completed all stages without a length stop.
From maximum billed output length on calibration only, take 1.75 times the
maximum by stage, round up to 128 tokens, then apply floors of 384 for prefix,
512 for specification and 768 for final. These rules gave stage caps
384/512/768 and 640/512/768 for the OpenAI and Anthropic routes respectively.
The settings are resource controls, not an equal-compute claim.

Shuffle the 45 previously untouched problems (seed 20261214). Keep the largest
prefix of that order that fits both models' price ceilings and output caps,
two 200,000-token cumulative input allowances, the spent ledger balance and
$0.25 headroom. The resulting 44 IDs and settings were committed at b198c80
before study dispatch (no public preregistration claimed). All planned finals
are assigned; no selection by correctness or retries. A null/empty turn
terminates that model/problem, preserving already observed finals. The
primary contrast is withheld for a model unless all its finals are present.
Other route/input/accounting failures stop new work.

The [study summary](../results/frontier-study-v2/summary.json) reports the
assigned/observed denominators, charges, scorer counts, fallback and length
counts, and task-paired change in policy advantage. Scores use the same
reference for both frozen rules. The interval is the paired, unadjusted
percentile bootstrap (10,000 draws, seed 17), not across-model inference.
The [secondary check](../results/frontier-study-v2/secondary.json) scores the
same responses directly with the upstream numeric evaluator, bypassing
upstream's model-based extraction. This check is descriptive.

Offline reproduction with the pinned benchmark sources already cached:

    python -m scripts.analyze_calibrated_transfer results/frontier-study-v2/events.jsonl.gz
    python -m scripts.calibrated_secondary results/frontier-study-v2/events.jsonl.gz /path/to/lost_in_conversation

For the second command use Microsoft lost_in_conversation commit
c865793fe34a929d316119b0451d01bd9183bcfd. No inference credentials are needed.
The first command checks both routes, all task allocations, response presence,
prompt hashes, intervention metadata, scores and cumulative ledger cost.
Do not run the paid collection scripts to reproduce the report.
