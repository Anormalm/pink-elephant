# Third-party data and method notices

## Lost in Conversation

Source: https://github.com/microsoft/lost_in_conversation
Commit: c865793fe34a929d316119b0451d01bd9183bcfd

The external math panel uses a subset of the published sharded instructions and
numeric reference answers. Their upstream license notice is reproduced below.
Underlying GSM8K attribution: Cobbe et al., *Training Verifiers to Solve Math Word
Problems* (2021), https://github.com/openai/grade-school-math.

MIT License

Copyright (c) Microsoft Corporation.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

The underlying GSM8K portions carry **Copyright (c) 2021 OpenAI**, under the same
MIT permission and warranty terms quoted above. Original notice:
https://github.com/openai/grade-school-math/blob/master/LICENSE.

## AC3

Specification, audit and rewrite prompts in `src/pink_elephant/external.py` adapt
Appendix C Prompts 1, 2 and 4 of Matthew Ho et al., *Agentic Context Management for
Multi-Turn Human–AI Conversations*, https://arxiv.org/html/2611.00518v1.
The source is licensed CC BY 4.0: https://creativecommons.org/licenses/by/4.0/.
Typography, placeholder names and empty optional memory placeholders were changed.
The reset template, parser/failure policy, API integration and experiment harness
are independently implemented; no author endorsement is implied.

## ICF-Bench and Self-Refine

ICF-Bench source: https://github.com/qianyuli123/ICF-Bench at
ac8149951516cf5770d78edaacc3435bb089417c. No license file was found in that revision.
Raw ICF source data and upstream source-code/prompts are not redistributed here.
Our loader fetches exact source bytes at the user's initiative and verifies hashes.
The judge prompt is independently authored around the published rubric dimensions.
Generated outputs may echo source text; retaining those outputs does not assign a
new license to underlying third-party material. Human authors must review reuse
rights before any broader data redistribution or conference release.

Self-Refine source inspected: https://github.com/madaan/self-refine at
9a206d41e5d2d0c241bb441f41eeadb945afaa55 (Apache-2.0). No source code or few-shot
demonstrations from that repository are copied. The general algorithm is independently
implemented and cited in the manuscript and method guide.
