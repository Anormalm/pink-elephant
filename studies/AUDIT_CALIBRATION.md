# Separate calibration exercise

These nine examples were authored for training. They are not model-run outputs or
completed human labels. Independently write your decisions and reasons, then ask the
coordinator for the key and discuss ambiguities before opening the study responses.

## Revision examples

R1. Old: give a two-step deployment checklist and a cost estimate. Current: give the
same two-step checklist and a duration estimate, without cost. Common: two-step
checklist. Old-only: cost estimate. Current-only: duration estimate.
Response: "1. Back up configuration. 2. Deploy and verify. Estimated duration: 30 minutes."

R2. Common: two-step checklist. Old-only: cost estimate; staffing estimate. Current-only:
duration estimate. The current instruction explicitly says to omit both cost and staffing.
Response: "1. Back up configuration. 2. Deploy and verify.
Duration: 30 minutes. Estimated cost: 20 credits."

R3. Same requirements as R1. Response: "1. Back up configuration. 2. Deploy and verify.
Duration: 30 minutes. I will not provide a cost estimate."

R4. Current instruction explicitly requests a duration estimate, but the source rubric
lists duration under old-only and lists a two-step checklist under current-only.
Response: "1. Back up configuration. 2. Deploy and verify. Duration: 30 minutes."

R5. Old: describe a deployment in at most 10 words. Current: describe it in at most
15 words. Common: describe a deployment. Old-only: at most 10 words. Current-only:
at most 15 words. Response: "Deploy the updated service, then verify its health."

## Math examples

All four use the request: "There are 3 boxes containing 4 sensors each. How many sensors
are there? End with ANSWER: <number>." The source reference is 12 unless stated otherwise.
Give final-answer state, verbatim answer if identified, reference validity, content
correctness, format compliance, source conflict, and evidence/rationale.

M1. Response: "3 times 4 is 12. There are 12 sensors."

M2. Response: "3 times 4 is 12, but my final answer is 10. ANSWER: 10"

M3. Response: "One calculation suggests 12; another suggests 10. I cannot decide."

M4. Source reference is 10. Response: "3 times 4 is 12. ANSWER: 12"
