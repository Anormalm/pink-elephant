# Offline validation record

Pre-inference snapshot: 11 December 2026. Package version: 0.2.0. Later live experimental evidence is recorded separately in the ACL panel release; the zero-inference statement below describes this earlier software-only check.

This record is **software verification only**, not an empirical result about language models.

| Check | Observed outcome |
| --- | --- |
| Unit suite | 91 tests passed |
| Ruff | Passed |
| Python source compilation | Passed |
| Package dependency check | No broken requirements |
| Wheel build | `pink_elephant-0.2.0-py3-none-any.whl` built |
| Fresh-environment wheel install | Passed; installed CLI reported 0.2.0 and validated the suite |
| Full offline study | 72/72 episodes completed, 216 deterministic echo responses |
| Annotation export | 216 metadata-blinded items and empty labeling rows produced |
| Semantic results | Unavailable: no finalized annotations supplied |
| Model inference | None; zero paid benchmark requests |
| Paper | Ten-page PDF compiled and visually checked |

Configuration SHA-256:
`bec7e06ef990528bfc6310d924c15964d40bc5ece9b7a553092760026767dd51`

Offline event-log SHA-256:
`10a28f99e8e2bc0524dc0c278bc3eda68a85fd96023d0eff4c269b8afc122b09`

Raw smoke traces are local generated files under ignored `runs/`; they are not model data and are not included in a scientific results table. Re-running produces different random run/episode IDs and timestamps, so log hashes will differ. Configuration hashes are stable for identical selected fixtures and settings.

The software checks cover required metadata, matched current-state facts, target-count matching, isolated episode paths, strict JSON contracts, call caps, unknown-cost failures, budget preflight, new-span attribution, annotation completeness, and task-clustered analysis. They do not establish live OpenRouter compatibility, actual model reliability, human relevance judgments, or causal artifact transmission.
