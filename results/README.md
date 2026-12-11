# Empirical release: 11 December 2026

These are real provider responses, not echo tests or human semantic annotations.

| Directory | Role | Responses |
| --- | --- | ---: |
| `acl2027/` | Final primary panel: 12 tasks, 8 conditions, 3 repetitions, 3 turns, 2 models | 1,728 |
| `acl2027-format-ablation/` | Explicitly post-hoc Haiku control: clean context vs target-free correct JSON example | 216 |
| `acl2027-operational/` | Excluded connectivity checks and provider-interrupted first panel | 554 |

`acl2027-review-audit/` is a post-hoc reanalysis of the existing primary/control data, not another set of responses. It records field-localized target matches, first-turn results, prompt equivalence, and family-exclusion diagnostics. The primary Haiku wording estimate changes sign when aggregation is excluded (+4.2 pp), so it is not a robust directional result. All 19 hit-bearing responses put the target in descriptive text, not in the supplied structured answer; this is not a human relevance label.

All primary/post-hoc assignments completed. Operational failures and unrun assignments remain in the separate archived logs. Google AI Studio returned a location restriction and was not retried or rerouted. No primary result is selected by passing a later validator.

Primary observations: GPT-4.1 mini has no exact target matches or strict contract failures. Haiku has target matches in 16/288 episodes; the negative-minus-neutral episode difference is -2.8 percentage points, with an exploratory task-bootstrap interval of [-11.1, 5.6]. Haiku has 293 invalid-JSON responses; 281 become valid after the explicitly post-hoc boundary-fence normalization. The remaining 12 are not repaired by this diagnostic. In the post-hoc control, strict failures occur in 36/36 clean episodes and 0/36 clean-plus-example episodes; neither arm has target matches. Degenerate bootstrap intervals are not evidence of population-level certainty.

The data establish neither semantic irrelevance nor general forgetting or artifact-transmission effects. The correct answer is supplied; contract validity is not independent task-solving accuracy or prose-quality evaluation.

## Reproduction without inference

```bash
python scripts/build_acl_report.py \
  results/acl2027/openai.events.jsonl.gz \
  results/acl2027/anthropic.events.jsonl.gz \
  --output reproduced-primary
python -m scripts.analyze_format_ablation \
  results/acl2027-format-ablation/anthropic.events.jsonl.gz \
  --output reproduced-ablation
python -m scripts.audit_acl_evidence --output reproduced-audit
```

Output directories must not already exist. Both JSON summaries reproduced byte-for-byte from released compressed logs on Python 3.12. Source/configuration/trace hashes, model metadata, usage and failure records are included. The operational release redacts provider account identifiers from error strings and records original/released hashes; original local logs were not modified.

The final `all_runs_accounting` in the ablation summary includes 2,498 observed responses, $2.1181544 in known reported API charges, and a conservative $8.4510928 budget debit. The latter intentionally double-counts reported upstream charges and includes a $4.214784 upper-bound debit for the ambiguous failed Google request. It is not a claim that Google billed that ceiling. The original approved total was $25; no account settings were changed.

## Software and manuscript verification

- All 114 unit tests and Ruff pass, including eight new audit tests. The package builds successfully.
- Primary and post-hoc analyses reproduce from released logs without network calls.
- The revised ACL review PDF has seven total pages, retains four pages of main content, and adds comparison/audit appendices. PDF compilation and visual checks are separate from scientific readiness.
- Semantic annotation, naturalistic repair, genuine generated-artifact handoffs and live CLI-agent evaluation are not supplied by this release.

Human authors must still verify the submission, declarations, author metadata, anonymity and any licensing decisions. No conference submission has been made.
