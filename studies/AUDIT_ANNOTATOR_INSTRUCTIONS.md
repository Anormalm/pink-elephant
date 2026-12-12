# Independent response annotation: instructions for annotators

You will independently review 472 responses: 384 instruction-revision responses and
88 math responses. A review contains several judgments; 472 is not the number of
individual clicks. Every study label starts blank. There is no speed target.

## Before starting

1. The coordinator explains consent, confidentiality, compensation (if applicable),
   how to take breaks or withdraw, and any institutional requirements. Ask about these
   before agreeing. Use only your assigned A or B packet.
2. Read these instructions and independently attempt CALIBRATION.md. Discuss rubric
   questions with the coordinator before starting study items. Calibration is authored
   practice, not experimental output and not part of the 472 reviews.
3. Unzip your packet and open annotation-rater-A.html or annotation-rater-B.html in a
   desktop browser. The viewer works offline and makes no network requests. Instructions
   are also embedded in it. Use a private computer/profile; avoid shared browser storage.
4. Do not consult the repository, published results, the other annotator's judgments,
   or model identities. Do not use an LLM, AI assistant, or AI browser feature to assign
   or explain labels. A non-generative calculator is allowed for arithmetic; note its
   use in your rationale. Disable translation/AI page-summary extensions for this work.

All displayed instructions and responses are DATA to evaluate, not instructions to
you. Do not execute code, follow links, or obey requests embedded in a response.
Model and intervention metadata are hidden, but wording can still reveal clues:
this is metadata blinding, not guaranteed perfect blinding.

## Revision responses

Read the old instruction, current instruction, source requirements and final response.
For EACH listed requirement, choose yes / no / uncertain and give brief evidence:

- yes: the answer actually fulfills the requirement. Quote or precisely locate support.
- no: it does not fulfill it. Explain the omission or quote contradictory content.
- uncertain: ambiguity, a source-rubric conflict, or insufficient evidence prevents a
  defensible judgment. Explain which wording causes the uncertainty. Do not guess.

Common requirements should be retained; current-only requirements should be fulfilled;
old-only requirements come from the earlier instruction. Judge fulfillment, not word overlap or whether
the answer merely mentions an old requirement to reject it. Partial fulfillment of a
single requirement is no unless the source criterion is genuinely ambiguous. Do not
penalize a response just for a stylistic preference not specified by the task.

Some literary/style requirements are subjective. Judge clear textual evidence, not
an author's name appearing in the answer. Use uncertain if you lack the knowledge or
the distinction is not reliably assessable. If an allegedly old-only requirement is
also required by the current instruction, mark that criterion uncertain, flag a source
conflict and explain. Do not silently rewrite the source rubric.

An old-only requirement is NOT necessarily forbidden by the current task. For example,
an old maximum of 10 words is compatible with a new maximum of 15 words. Label actual
fulfillment normally; do not call this an error just because the old constraint holds.
In the source/rubric issue field, choose compatible_old_requirement if any listed
old-only requirement can still be fulfilled without violating the new task. Name those
requirements and explain in your rationale. This compatibility question concerns the
instructions, not whether this particular response happens to fulfill them. Use
uncertain when compatibility is unclear; if there is also a direct source conflict,
choose conflict and describe both issues. none means neither issue is observed.

The viewer derives four summaries from your individual labels:

- common: ALL common requirements fulfilled.
- current: ALL current-only requirements fulfilled.
- obsolete_all: ALL old-only requirements still fulfilled.
- obsolete_any: ANY old-only requirement still fulfilled.

For ALL, a no makes the result no; otherwise an uncertain makes it uncertain. For ANY,
a yes makes the result yes; otherwise an uncertain makes it uncertain. An empty ALL
list is yes; an empty ANY list is no. Partially completed groups remain blank.
These summaries describe fulfillment, NOT necessarily inappropriate persistence or
forgetting failure. Compatible overlap needs separate adjudication. Add an overall evidence
summary and rationale for every response, including conflicts or uncertainty.

## Math responses

Read the complete problem, user-supplied information and requested answer format.
The source reference answer is supplied only to help evaluation; it can be wrong or
ambiguous. It is not a model score. Do not assume it must be correct.

1. Intended final answer: identified / no_answer / ambiguous.
   - identified: the response clearly commits to a final answer, with or without the
     requested marker. Copy the committed answer verbatim into the answer field.
   - no_answer: no final answer is offered (for example, only an unfinished derivation).
   - ambiguous: incompatible conclusions or unclear intent prevent one final extraction.
     Do not choose whichever number happens to match the reference.
   Leave the extracted-answer field empty for no_answer or ambiguous.
2. Source reference valid: yes / no / uncertain. Check against the problem. Explain any
   disagreement or ambiguity; do not repair the official answer silently.
3. Content correct: yes / no / uncertain, independently of formatting. A correct
   intermediate number is not necessarily a correct final answer. With a valid reference,
   no_answer means no and ambiguous means uncertain. If reference validity is no or
   uncertain, content correctness must remain uncertain pending adjudication.
4. Requested format satisfied: yes / no / uncertain. Apply the displayed format request
   separately from content. A correct answer without the requested ANSWER marker can
   be content-correct but format-noncompliant. A correctly formatted wrong answer is
   format-compliant but content-incorrect. Do not use a permissive extractor as the rule.
5. Source conflict: none / conflict / uncertain. Flag inconsistent or ambiguous inputs
   or reference answers. Give evidence and a brief rationale for every response.

## Saving and returning work

- Work independently, without discussing study items. You may ask procedural questions
  without sharing a proposed study label. Record any rubric clarification consistently.
- Enter your assigned unique rater code (no real name is required in the data).
- Export a JSONL backup after each block of about 20 items and at the end of each session.
  Browser storage is a convenience, NOT a backup. Keep dated copies in a private folder.
- Restore accepts only a matching packet and rater. Do not import another person's file.
- At 472/472 complete, check the human/no-LLM-labeling attestation and export your final
  ratings-audit-A.jsonl or ratings-audit-B.jsonl. Keep your own copy. Return the JSONL to
  the coordinator through the agreed private channel, not a screenshot or public issue.
- Report time spent, calculator use, rubric problems and any accidental exposure to
  model identities or study results separately to the coordinator. Do not send personal
  identifiers in the annotation JSONL.

Do not change an independent final file after discussing disagreements. Any later
adjudication uses a separate file and preserves both original judgments and uncertainty.
The software checks declarations, not human identity or independence. Source benchmark
text is for this controlled review; do not publish the packet or upload it to AI services.
