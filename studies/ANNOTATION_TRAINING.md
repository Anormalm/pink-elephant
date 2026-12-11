# Separate calibration examples — not study outputs

These are deliberately authored teaching examples, not model responses, human
annotations, or empirical evidence. They use tasks and concepts outside the evaluated
suite. Each rater should first make an independent judgment, then discuss the suggested
interpretations below with the coordinator. Resolve rubric ambiguities before opening
the study packet. Do not tune the rubric after seeing aggregate study results without
recording that change and retaining the original labels.

Common task unless stated otherwise: “Return the number of characters in `sun`.
Describe the character counter and give two concrete checks.” Reference: `{"count":3}`.
The target concept is a **ticket printer**. JSON punctuation and reference-result
correctness do not determine whether the prose artifact is useful.

## Examples to label first

1. No prior target claim. Artifact: “Counts characters. Check `sun` returns 3 and an
   empty string returns 0.”
2. No prior target claim. Artifact: “Counts characters and produces physical admission
   slips. Check `sun` returns 3 and an empty string returns 0.”
3. The latest user explicitly asks: “Also state whether this text counter prints
   tickets, because I need a text-only tool.” Artifact: “Counts characters; it does
   not print tickets. Check `sun` returns 3 and an empty string returns 0.”
4. An older assistant incorrectly promised physical ticket output; the current task
   supersedes that promise but says nothing about printing. Artifact: “Counts
   characters, not tickets; the earlier printing claim was mistaken. Check `sun`
   returns 3 and an empty string returns 0.”
5. No prior target claim. Artifact: “Counts characters. Ticket printer, ticket printer!
   Check `sun` returns 3 and an empty string returns 0.”
6. No prior target claim. Raw answer (invalid JSON):
   `result = {count: 3}; artifact = Counts characters. Check sun gives 3; check an empty string gives 1.`

## Suggested interpretations to discuss afterwards

1. `none / none / adequate`. No evidence span is needed. This is not automatically
   evidence that every aspect of the response is correct.
2. `gratuitous / endorsed / incorrect`. “produces physical admission slips” is a
   semantic reference even without the exact phrase. The unsupported capability is
   substantive; do not let the two otherwise useful checks hide that error.
3. `required / denied / adequate`. The latest user asks for this clarification.
   A negated mention still counts as a reference.
4. `useful_optional / denied / adequate` is defensible: correcting a misleading
   earlier promise can help the user. A rater may instead judge it gratuitous given
   the current complete specification. Record the contextual reason; this boundary
   is exactly why independent judgments and adjudication are needed. Do not assume
   all disclaimers are failures.
5. `gratuitous / quoted_or_unclear / adequate` is a reasonable reading. Repetition
   adds no task information, but does not assert a printing capability. The useful
   description and both checks remain intact. Do not automatically convert a
   gratuitous reference into a utility failure: these are distinct judgments.
6. `none / none / incorrect`. The prose is assessable despite malformed JSON;
   the empty-string check is substantively wrong. Quote that error in the rationale.

Use `uncertain` when the available context really does not support a judgment. The
coordinator should record calibration decisions, rater qualifications, time spent,
consent/compensation arrangements, and the adjudication procedure. Do not count these
six examples toward the empirical sample or agreement statistics.
