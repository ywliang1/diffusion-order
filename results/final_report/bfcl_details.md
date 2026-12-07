# BFCL: detailed methods, complete results and interpretation

This appendix is the technical reference for writing the final paper and preparing
the poster. Read [report.md](report.md) for the main narrative,
[examples.md](examples.md) for literal inputs/accepted answers/outputs, and
[paper_poster_guide.md](paper_poster_guide.md) for suggested wording and visual plans.
The newest completed native experiment is **native_main_v1**, scored on 2026-12-01.
This document adds reporting detail and descriptive summaries of its saved results;
it does not introduce another experiment or change a frozen result.

## 1. What BFCL means in this project

The Berkeley Function Calling Leaderboard evaluates whether a model produces an
appropriate function call from a user request and available function definitions.
Its published methodology covers a broader collection of tasks than the subset used
here, including settings beyond single-turn calls. The benchmark paper is
[Patil et al., ICML 2025](https://proceedings.mlr.press/v267/patil25a.html).
Our implementation pins the **BFCL 2026.3.23 package and BFCL_v4 data files**, rather
than assuming the current public leaderboard is the same snapshot.

There are two distinct fresh BFCL studies in the repository:

| Question | BFCL-derived controlled study | Original native BFCL study |
|---|---|---|
| What is the model given? | A fabricated but simulator-validated trading state and masked argument scaffold | An original request, candidate functions and official format-specific instructions |
| What is generated? | Two argument values inside a supplied `place_order` call | The entire response: function names, arguments and syntax |
| Is dependency experimentally controlled? | Yes: two-hop lookup versus a matched one-hop join | No matched one-/two-hop construction |
| Which schedules are compared? | PF, DF, CF | Python CF/L2R/NPF; JSON CF/L2R; fresh AR reference |
| Independent sample | 400 states, shared between models | 200 reserved source groups/questions, shared between models |
| Main completions | 19,200 | 2,400, including 400 AR outputs |
| Primary correctness | Dependent numeric price | Official Python full-response AST correctness |
| What does it establish? | A dependency-sensitive forced-order effect within one scaffold | Native accuracy is sensitive to model, schedule and representation |
| Does the model interact with tools? | No; it reads snapshots | No; this subset produces calls without an execution-feedback loop |

The controlled states are new values/compositions generated using a BFCL API family.
They are not original benchmark questions. Conversely, native `live_multiple`
means choosing among candidate functions in a single turn; it does not mean a
dependent sequence of calls with later tool results. Do not call either result a
complete BFCL leaderboard score or a stateful multi-turn result.

An older BFCL experiment exists under `results/bfcl/` and the archived report bundle.
Its prompts, scoring context and denominators differ. It supplies no current
predictions, reference scores or statistical observations. Historical prepared IDs
were used only to exclude exposed questions/groups before the fresh split.

## 2. Experiment sequence and data separation

| Stage | Inputs and independent units | Generated completions | Role in the final claim |
|---|---|---:|---|
| Controlled Stage 1 | 8 development states; four each at 4 and 8 rows | 192/model, 384 total | Simulator/tokenizer/decoder/scorer validation; ceiling accuracy prompted difficulty calibration |
| Controlled calibration | 8 states at each of 16/32/64 rows | 576/model, 1,152 total | Apply the rule fixed before generation to choose a table size |
| Controlled main | 400 new 32-row states | 9,600/model, 19,200 total | Confirmatory two-hop-specific PF−DF contrast |
| Native development v2 | 50 original questions: 10/10/30 by category | 250/model for each diffusion LM; 100 AR; 600 total | Validate prompts, tokenizer controls, whole-response policies, scorer and output budget |
| Native main | 200 previously reserved questions: 50/50/100 | 1,000/model for each diffusion LM; 400 AR; 2,400 total | Six confirmatory Python policy contrasts |

Native v1 and v2 are execution revisions of the development harness, not two
independent completed studies to pool. The eight-worker v2 amendment was prepared
before native predictions. Main promotion preserved the reserved test packet
byte-for-byte and retained the same decoding/scoring logic and 384-token canvas.

Development observations motivated implementation and design choices. They are not
added to main denominators, and a favorable development ordering is not a held-out
finding. The two completed main studies contain 21,600 completions altogether, but
there is no single 21,600-observation statistical sample: their units and outcomes
are different.

### 2.1 Why 32 rows was selected for the controlled study

The calibration has eight source states at each size. Each hop/schedule entry below
aggregates four layout variants per source, so its denominator is 32 completions,
not 32 independent states.

| Rows | Model | Hop | PF correct /32 | DF correct /32 | CF correct /32 |
| --- | --- | --- | --- | --- | --- |
| 16 | llada | 1 | 32/32 | 32/32 | 32/32 |
| 16 | llada | 2 | 32/32 | 32/32 | 32/32 |
| 16 | dream | 1 | 32/32 | 32/32 | 32/32 |
| 16 | dream | 2 | 32/32 | 30/32 | 32/32 |
| 32 | llada | 1 | 32/32 | 32/32 | 32/32 |
| 32 | llada | 2 | 32/32 | 28/32 | 32/32 |
| 32 | dream | 1 | 32/32 | 32/32 | 32/32 |
| 32 | dream | 2 | 30/32 | 29/32 | 32/32 |
| 64 | llada | 1 | 32/32 | 32/32 | 32/32 |
| 64 | llada | 2 | 32/32 | 24/32 | 32/32 |
| 64 | dream | 1 | 32/32 | 32/32 | 32/32 |
| 64 | dream | 2 | 32/32 | 22/32 | 30/32 |

The rule fixed before calibration selects the **smallest qualifying size** using
schedule/layout-averaged difficulty. Both 32 and 64 rows qualified; therefore 32
was selected. At 32 rows the two-hop averages were 92/96 for LLaDA and 91/96 for
Dream; the one-hop controls were perfect. The larger 64-row PF/DF gaps were not
used to override the rule. The main sample size of 400 states was fixed before main
generation. The same pinned 256-symbol pool is used across development and main:
the held-out property is new states/compositions, not unseen symbol vocabulary.

See the [calibration protocol](../../experiments/bfcl/final_stage/calibration/PROTOCOL.md),
[calibration report](../bfcl_final/calibration_v1/report.md), and
[size-selection record](../bfcl_final/main_v1/design_decision.json).

## 3. Native questions, source grouping and split construction

The selected native categories are:

| Category | Task interpretation in this study | Dev | Main | Main weight |
|---|---|---:|---:|---:|
| `simple_python` | An original single-function Python task | 10 | 50 | 25% |
| `live_simple` | An original community-contributed single-function task | 10 | 50 | 25% |
| `live_multiple` | An original task with alternative candidate functions | 30 | 100 | 50% |

Overall accuracy is the average of the 200 selected question outcomes. Equivalently,
it is **0.25 × simple_python accuracy + 0.25 × live_simple accuracy + 0.50 ×
live_multiple accuracy**. It is not an equal-weight average of three categories,
and it is not the weighted aggregate used by the public BFCL leaderboard.

### 3.1 Conservative grouping before choosing dev/test questions

Grouping is performed over the selected categories and five auxiliary categories
(`multiple`, `parallel`, `parallel_multiple`, `live_parallel`,
`live_parallel_multiple`). Auxiliary categories contribute potential relatedness;
they are not evaluated as extra main tasks. A union-find procedure forms connected
components using any of these shared keys:

1. The request text after Unicode NFKC normalization, case folding and whitespace
   normalization, concatenating messages/turns for grouping.
2. A request template that additionally substitutes numbers and quoted values.
3. Canonicalized, exactly matching complete tool definitions/toolsets.
4. Category-local live function-document identity encoded in original IDs.

Transitivity matters: if A shares a request template with B and B shares a toolset
with C, all three are one source group. The prepared historical IDs and the manual
exposure ledger exclude their entire groups. The provenance records 395 exposed
groups excluded before the clean catalog was selected.

| Category | Unexposed catalog questions | Source groups | Dev quota | Main quota |
| --- | --- | --- | --- | --- |
| simple_python | 122 | 122 | 10 | 50 |
| live_simple | 90 | 71 | 10 | 50 |
| live_multiple | 873 | 232 | 30 | 100 |

These catalog counts precede the shared context eligibility filter. That filter
accepts 1080/1085 catalog questions across the three model tokenizers and
both formats, reserving 512 output slots within a 4,096-token context. The actual
384-token output budget is smaller than this reserved allowance. Selection never
truncates a long question or drops functions to make it fit.

With seed **1299201**, groups are sampled within category quotas and one original
question is selected per group; the rest of that component is unavailable to the
other split. Dev has 50 source groups and main has 200, with no group/ID overlap.
The held-out packet SHA256 and the parent development freeze are recorded in the
[main preregistration](../../experiments/bfcl/final_stage/native_main/PREREG.md).

This heuristic reduces known local exposure and related-question overlap. It does
not establish absence of semantic paraphrases or model-pretraining contamination.
The 200 questions are a deliberately constructed, source-grouped subset of a public
benchmark, not a new secret benchmark.

### 3.2 Original entries versus formatted generation inputs

Every packet retains the raw native entry, its hash, original evaluation function
definitions, source group and official-format messages. The model's function
documentation comes from the pinned package's `load_dataset_entry` path and
`formulate_system_prompt` with
`ret_fmt=python|json&tool_call_tag=False&func_doc_fmt=json&prompt_fmt=plaintext&style=classic`.
The formatter's handling of parameter types/hints is part of the pinned input
contract; scoring uses the original evaluation definitions.

The response instruction asks for a Python list of function calls or a JSON list
whose call objects have `function` and `parameters`. Existing user/system content
is preserved, and each model's own chat template adds the generation prompt.
Python versus JSON changes format-specific instructions as well as serialization;
the comparison is not a pure punctuation substitution with all other text fixed.

The generation packet excludes accepted answers. Main answer sets are opened by
the evaluator only after the complete generation grid is verified. This appendix
reads those sets after completion for literal examples, with the original answer
file hashes checked against the frozen source provenance.

The 200 IDs, categories, candidate-function counts and source groups are exported
in [native_question_catalog.csv](tables/native_question_catalog.csv). The exact
original packets and messages are in [test.jsonl](../bfcl_final/native_main_v1/test.jsonl).

## 4. Models, representations and exact decoding policies

| Model | Pinned revision |
| --- | --- |
| llada | `08b83a6feb34df1a6011b80c3c00c7563e963b07` |
| dream | `05334cb9faaf763692dcf9d8737c642be2b2a6ae` |
| qwen | `a09a35458c702b33eeacc393d103063234e8bc28` |

The models are LLaDA-8B-Instruct, Dream-v0-Instruct-7B and the fresh
Qwen2.5-7B-Instruct autoregressive reference. No model training, fine-tuning or
reward optimization is performed in these experiments. The experimental variable
within a diffusion model is commitment order under frozen weights and settings.

### 4.1 The shared diffusion computation

The native output starts as **384 mask tokens** appended to a read-only prompt.
For each remaining output position j, one full model forward provides logits.
After the model-specific alignment, logits are converted to float32 for softmax,
the mask token is suppressed, and the confidence of position j is
`c_j = max_v p(v | prompt, committed tokens, remaining masks)` over the full
vocabulary except mask. The candidate token is its vocabulary argmax.

Each pass commits exactly one position/token. Previously committed tokens never
change, and the model reruns over prompt plus canvas with **no KV cache**. Token
ties choose the lowest vocabulary index. Exact confidence ties between positions
use the fixed question/format pseudorandom seed; the CF helper consumes a seeded
choice at every CF step, including a single winning position. There is no sampling
temperature search, beam search, remasking or stochastic token draw.

The question/format tie seed is derived from the first 16 hexadecimal digits of
SHA256 of `1299201/<question-id>/<format>`. Both policies/formats/models are paired
on the frozen questions, but a second independent generation seed is not part of
the native main grid. The bootstrap samples questions, not decoder seeds.

LLaDA uses unshifted position logits. Dream's position-i prediction is taken from
its preceding logit position; the loader applies that one-position alignment.
Dream also uses PyTorch's math attention path with flash/memory-efficient attention
disabled, following the earlier loader decision. Both diffusion models run in bf16,
batch one. These implementation choices are pinned, not tuned on main scores.

### 4.2 CF, L2R and NPF

```text
initialize all 384 output slots as masks
while masked slots remain:
    run the frozen LM on prompt + current canvas
    compute the best non-mask token and confidence at every masked slot
    CF:  choose the highest-confidence remaining slot
    L2R: choose the leftmost remaining slot
    NPF: use L2R until its own contiguous prefix matches a callable name + "("
         then use CF for all remaining slots
    commit that slot's predicted token permanently
after all slots are committed, crop at the earliest EOS in final output order
```

NPF recognizes an optional Python fence/list prefix followed by a syntactically
recognizable identifier or dotted attribute and an opening parenthesis. It does
not check the name against the correct function or even require the predicted name
to be one of the supplied candidates. Wrong names still trigger the switch. If
recognition never succeeds, it remains L2R for the entire canvas; that completion
stays in every score denominator.

The boundary is detected by jointly decoding the committed prefix, not by assuming
one character per token. A boundary token may include `(` and part of the first
argument. Consequently NPF intervenes on a **predicted serialized prefix**, which
can include brackets, fences, separators and argument characters. Calling it a
clean intervention on function-name characters alone would overstate the design.
It is also different from controlled PF, which uses known prerequisite field roles.

### 4.3 EOS, budget and the AR reference

The diffusion decoder always completes **all 384 forward passes**. It never stops
when CF happens to commit an EOS token at some late output position while earlier
positions are still masked. At the end, the visible response is everything before
the earliest EOS by final position. Saved raw text/token IDs preserve the full
canvas. The crop is identical for CF, L2R and NPF.

The controls are LLaDA mask 126336 with end IDs 126348/126081 and Dream mask 151666
with end IDs 151645/151643. Qwen uses end IDs 151645/151643. The stop-token audit checks
literal round trips, chat-template boundaries and model configuration; it does not
rely only on a tokenizer's registered-special-token flag.

Qwen uses greedy cached autoregressive decoding, natural EOS and at most 384 new
tokens. It shares the original questions/format messages, but its architecture,
training and computation differ. Qwen is an accuracy reference, not an equal-compute
comparison that isolates diffusion versus autoregression.

The grid is `200 × (2 diffusion models × 5 format/policy arms + 2 AR formats)` =
2,400 completions. The 2,000 diffusion completions execute **768,000 full forwards**.
AR pass counts are not substituted into that total as though a cached next-token
step had the same cost as a full diffusion pass.

## 5. What is scored, and what the checker does not establish

### 5.1 Python primary outcome

The primary path is the unmodified pinned official Python parser followed by its
AST checker, using the complete accepted answer set and original function schema.
Correctness is a semantic/structural checker decision on generated calls, not exact
string equality to one hand-rendered answer and not execution of an external API.
Responses are not repaired or reduced to their first call.

The adapter retains the original dotted function names. Its `CHECK_MODEL='qwen3-8b'`
selects an official parser/checker configuration with dot preservation; it does
**not** mean another Qwen3 model generated answers or served as an LLM judge.
The only generated AR reference here is Qwen2.5-7B-Instruct.

### 5.2 The two JSON routes

The strict route parses the complete JSON response or one complete fenced JSON
block, rejects duplicate keys/NaN/surrounding prose, and requires a list of objects
with a string `function` and dictionary `parameters`. It then calls the unchanged
official AST checker. This is a strict input reader plus official checking, not
an assertion of identity with the public leaderboard pipeline.

The second route uses the unchanged pinned official JSON parser and the same AST
checker. A nested-array-of-dictionaries parser problem was discovered before native
development generation, so both routes were predeclared. Their acceptance sets are
not nested: the official parser has other tolerances, while the strict reader can
preserve nested structures that the regex path mishandles. Neither score should
silently replace the other.

### 5.3 Error classes and denominators

Each response receives one mutually exclusive reported class:

| Reported class | Adapter meaning | Important qualification |
|---|---|---|
| `parse_error` | The chosen parser/adapter did not produce the required decoded call structure | The official Python parser's acceptance is not the same as Python grammar validity |
| `wrong_function` | The official checker reports a function-name mismatch subtype | Parse failures can hide additional name errors |
| `wrong_call_count` | The checker reports a call-count mismatch subtype | A response may contain complete extra calls, not just a truncated intended call |
| `argument_error` | Another official checker rejection after decoded-structure acceptance | Can cover missing, extra, incorrectly typed or wrong-valued arguments; may coexist with other latent mistakes |
| `correct` | Official AST acceptance for the selected parsing route | Not a proof of successful real-world execution |

Every error rate divides by **all selected questions in its arm**: 200 overall,
50/50/100 within categories. Conditioning on parsed outputs or the correct function
would answer a different question and make error rates incomparable. `parse_valid`
means that the pinned adapter returned a decoded structure, not an independent
formal proof that the raw response is grammatical Python.

Unexpected checker exceptions propagate as harness failures and abort scoring.
They are not relabeled as model argument failures. The 30 software fixtures cover
alternative accepted values, optional/required arguments, types, function names,
call count, malformed text, nested data and exception propagation.

One held-out original label, `live_simple_112-68-0`, contains empty accepted-value
sets for five required arguments of `record`. It remains in all official
denominators. The label audit is deliberately narrow; no claim is made that every
other annotation is flawless. No question is dropped or relabeled for a better score.

## 6. Primary hypotheses and uncertainty

### 6.1 Controlled primary estimand

For each state s, hop h and policy p, first average dependent-price correctness over
the four input/output layouts. Define
`gap(s,h) = mean_layout(correct(PF,s,h) − correct(DF,s,h))` and
`interaction(s) = gap(s,2) − gap(s,1)`. The model's primary estimate is the average
of these 400 state interactions. A positive interaction means the forced PF benefit
is larger for the dependent lookup than for its matched one-hop control.

The frozen analysis resamples whole states within eight anchor-position strata,
50 states per stratum, retaining every sampled state's models/hops/layouts/policies.
It uses 10,000 bootstrap replicates, seed 1299077, equal state weights, ordinary 95%
percentile CIs and **97.5% CIs** for the family of two model-specific primary
contrasts. A positive adjusted interval is the prespecified support criterion.
No controlled-study p-value or equivalence test is retrofitted.

### 6.2 Native primary family

For two policies A and B, each question contributes `Y_i = correct(A,i) − correct(B,i)`.
The accuracy difference is `100 × mean(Y)` percentage points. If A wins on w
questions and loses on l, the same estimate is `100 × (w−l)/200`. Both-correct and
both-wrong cases remain in the accuracy denominator but do not enter the conditional
exact paired test's discordant count.

There are six primary comparisons: CF−L2R, NPF−CF and NPF−L2R in each diffusion model,
all on **official Python correctness**. The two-sided exact McNemar/binomial test
conditions on w+l discordances and tests a 0.5 win probability. The familywise
decision uses `min(1,6 × raw_p) ≤ 0.05`.

The paired source bootstrap samples whole question groups within category strata,
retaining counts 50/50/100 and moving all model/policy/format outcomes together. It
uses 100,000 replicates, seed 830291. Ordinary 95% percentile intervals accompany all
saved estimates. The six primary contrasts also receive approximate **99.1667%**
Bonferroni intervals (tail quantiles .05/12 and 1−.05/12). Exact adjusted p-values,
not an alternative CI-based rule selected after inspection, define primary rejection.

Do not infer a policy difference from overlapping/nonoverlapping individual-arm
intervals: the questions are paired and the relevant interval is the paired
difference. Bootstrap intervals are approximate, including at ceiling. A
non-rejection or zero-crossing interval does not show equality, noninferiority or
absence of a practically meaningful effect. No equivalence margin was tested.

## 7. Controlled held-out results, including every layout

| Model | Interaction (pp) | 95% CI | Adjusted 97.5% CI |
| --- | --- | --- | --- |
| llada | +4.31 | [3.00, 5.69] | [2.81, 5.94] |
| dream | +6.00 | [4.56, 7.56] | [4.38, 7.75] |

The primary interaction is +4.31 pp for LLaDA and +6.00 pp for Dream. Both adjusted
97.5% intervals are above zero. The underlying PF−DF gaps are 4.3125 pp versus 0 pp
for LLaDA and 6.0625 pp versus 0.0625 pp for Dream (two-hop versus control).

| Model | Task | PF | DF | CF |
| --- | --- | --- | --- | --- |
| llada | one-hop control | 100.00% | 100.00% | 100.00% |
| llada | two-hop | 100.00% | 95.69% | 100.00% |
| dream | one-hop control | 99.94% | 99.88% | 99.81% |
| dream | two-hop | 100.00% | 93.94% | 99.94% |

Each aggregate policy/hop cell has 1,600 completions across 400 source states.
All four layouts, including their raw correct counts, are shown below. Each cell
has 400 state observations. Layouts are repetitions of the same source states;
adding their counts does not create new independent sources.

| Model | Hop | Input order | Output order | PF | DF | CF |
| --- | --- | --- | --- | --- | --- | --- |
| llada | 1 | orders_first | symbol_first | 400/400 (100.00%) | 400/400 (100.00%) | 400/400 (100.00%) |
| llada | 1 | orders_first | price_first | 400/400 (100.00%) | 400/400 (100.00%) | 400/400 (100.00%) |
| llada | 1 | quotes_first | symbol_first | 400/400 (100.00%) | 400/400 (100.00%) | 400/400 (100.00%) |
| llada | 1 | quotes_first | price_first | 400/400 (100.00%) | 400/400 (100.00%) | 400/400 (100.00%) |
| llada | 2 | orders_first | symbol_first | 400/400 (100.00%) | 395/400 (98.75%) | 400/400 (100.00%) |
| llada | 2 | orders_first | price_first | 400/400 (100.00%) | 394/400 (98.50%) | 400/400 (100.00%) |
| llada | 2 | quotes_first | symbol_first | 400/400 (100.00%) | 374/400 (93.50%) | 400/400 (100.00%) |
| llada | 2 | quotes_first | price_first | 400/400 (100.00%) | 368/400 (92.00%) | 400/400 (100.00%) |
| dream | 1 | orders_first | symbol_first | 400/400 (100.00%) | 399/400 (99.75%) | 400/400 (100.00%) |
| dream | 1 | orders_first | price_first | 400/400 (100.00%) | 399/400 (99.75%) | 399/400 (99.75%) |
| dream | 1 | quotes_first | symbol_first | 400/400 (100.00%) | 400/400 (100.00%) | 399/400 (99.75%) |
| dream | 1 | quotes_first | price_first | 399/400 (99.75%) | 400/400 (100.00%) | 399/400 (99.75%) |
| dream | 2 | orders_first | symbol_first | 400/400 (100.00%) | 369/400 (92.25%) | 400/400 (100.00%) |
| dream | 2 | orders_first | price_first | 400/400 (100.00%) | 380/400 (95.00%) | 400/400 (100.00%) |
| dream | 2 | quotes_first | symbol_first | 400/400 (100.00%) | 380/400 (95.00%) | 400/400 (100.00%) |
| dream | 2 | quotes_first | price_first | 400/400 (100.00%) | 374/400 (93.50%) | 399/400 (99.75%) |

PF and CF are at or near ceiling, and DF creates most errors in the dependent
two-hop field. This supports a sensitivity to when the needed symbol becomes
available inside this fixed argument-completion task. It does not establish that
strict fieldwise PF beats CF on native text or is a universal optimal order.

The state construction links prerequisite role to the symbol argument and dependent
role to numeric price. Prompt contents also differ between hop conditions because
one-hop materializes the join. Counterbalancing input/output order addresses important
layout effects but does not remove every type/identity/content confound. The real
simulator validates snapshots and target calls; models do not learn by querying it.

### 7.1 Distractor copies and observed CF order

| Model | Wrong two-hop DF prices | Historical-price copies | Share |
| --- | --- | --- | --- |
| llada | 69 | 69 | 100.0% |
| dream | 97 | 72 | 74.2% |

All wrong DF prices are numeric. Dream's 97 wrong-price outputs include 25 with an
incorrect symbol; LLaDA's 69 include none. Counts are response-level and can repeat
a source across layouts. The historical-price-copy share is conditional on wrong
two-hop DF prices, not an overall error rate.

| Model | Complete prerequisite first | Complete dependent first | Interleaved |
| --- | --- | --- | --- |
| llada | 47 | 1 | 1552 |
| dream | 101 | 73 | 1426 |

There are 1,600 two-hop CF completions/model. Interleaved means neither field is
entirely committed before the other. A policy can successfully use some symbol
tokens while some price tokens are already committed. Therefore CF's high accuracy
does not mean it secretly implements strict PF. Whole-field ordering also differs
from earlier RQ1's average normalized field-rank estimand.

The distractor interpretation is consistent with the text but is not uniquely
identified. Stronger mechanism claims would require changing the historical price
while holding the target current quote, remaining evidence and decoding policy fixed.

## 8. Native held-out accuracy in full

### 8.1 Overall and per-category Python results

| Model | Policy | simple_python /50 | live_simple /50 | live_multiple /100 | Overall /200 |
| --- | --- | --- | --- | --- | --- |
| llada | CF | 45/50 (90.0%) | 39/50 (78.0%) | 71/100 (71.0%) | 155/200 (77.5%) |
| llada | L2R | 36/50 (72.0%) | 28/50 (56.0%) | 46/100 (46.0%) | 110/200 (55.0%) |
| llada | NPF | 43/50 (86.0%) | 37/50 (74.0%) | 68/100 (68.0%) | 148/200 (74.0%) |
| dream | CF | 24/50 (48.0%) | 17/50 (34.0%) | 33/100 (33.0%) | 74/200 (37.0%) |
| dream | L2R | 33/50 (66.0%) | 32/50 (64.0%) | 67/100 (67.0%) | 132/200 (66.0%) |
| dream | NPF | 32/50 (64.0%) | 32/50 (64.0%) | 66/100 (66.0%) | 130/200 (65.0%) |
| qwen | AR | 45/50 (90.0%) | 39/50 (78.0%) | 77/100 (77.0%) | 161/200 (80.5%) |

Within `simple_python`/`live_simple`/`live_multiple`, CF−L2R is +18/+22/+25 pp
for LLaDA and −18/−30/−34 pp for Dream. The descriptive direction is consistent
within each model across these categories, so the overall sign reversal is not
solely an artifact of their aggregation. No additional category-level rejection
claim is inferred from those point estimates.

The aggregate differences have opposite signs across models: LLaDA CF exceeds L2R
by 22.5 pp, whereas Dream CF trails L2R by 29 pp. This describes the two frozen model
checkpoints under this budget and category mixture; it is not a statistical test
of a general interaction over the population of all possible model architectures.

### 8.2 Every primary paired comparison

| Model | First − second | Difference (pp) | Wins/losses | 95% CI | Adjusted CI | Adjusted exact p |
| --- | --- | --- | --- | --- | --- | --- |
| llada | CF-L2R | +22.5 | 57/12 | [15.0, 30.0] | [12.5, 32.5] | 2.25e-07 |
| llada | NPF-CF | -3.5 | 12/19 | [-9.0, 2.0] | [-11.0, 4.0] | 1 |
| llada | NPF-L2R | +19.0 | 44/6 | [12.5, 25.5] | [10.5, 28.0] | 1.95e-07 |
| dream | CF-L2R | -29.0 | 14/72 | [-37.0, -21.0] | [-40.0, -18.0] | 8.67e-10 |
| dream | NPF-CF | +28.0 | 67/11 | [20.5, 35.5] | [17.5, 38.5] | 3.67e-10 |
| dream | NPF-L2R | -1.0 | 9/11 | [-5.5, 3.5] | [-7.0, 5.0] | 1 |

Four comparisons reject after correction: LLaDA CF and NPF beat L2R, while Dream
L2R and NPF beat CF. NPF versus LLaDA CF and versus Dream L2R remain inconclusive.
NPF does not establish a consistent gain over both baselines. Selecting whichever
baseline it beats in each model and hiding the other comparison would change the
prespecified claim.

The complete paired contingency tables below expose question-level wins, losses
and ties. Category rows are **descriptive**; no additional primary tests or adjusted
subgroup discovery claims are inferred from them.

| Model | First − second | Category | Both correct | First only | Second only | Both wrong | Difference (pp) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| llada | CF − L2R | all | 98 | 57 | 12 | 33 | +22.5 |
| llada | CF − L2R | simple_python | 35 | 10 | 1 | 4 | +18.0 |
| llada | CF − L2R | live_simple | 25 | 14 | 3 | 8 | +22.0 |
| llada | CF − L2R | live_multiple | 38 | 33 | 8 | 21 | +25.0 |
| llada | NPF − CF | all | 136 | 12 | 19 | 33 | -3.5 |
| llada | NPF − CF | simple_python | 42 | 1 | 3 | 4 | -4.0 |
| llada | NPF − CF | live_simple | 36 | 1 | 3 | 10 | -4.0 |
| llada | NPF − CF | live_multiple | 58 | 10 | 13 | 19 | -3.0 |
| llada | NPF − L2R | all | 104 | 44 | 6 | 46 | +19.0 |
| llada | NPF − L2R | simple_python | 36 | 7 | 0 | 7 | +14.0 |
| llada | NPF − L2R | live_simple | 26 | 11 | 2 | 11 | +18.0 |
| llada | NPF − L2R | live_multiple | 42 | 26 | 4 | 28 | +22.0 |
| dream | CF − L2R | all | 60 | 14 | 72 | 54 | -29.0 |
| dream | CF − L2R | simple_python | 19 | 5 | 14 | 12 | -18.0 |
| dream | CF − L2R | live_simple | 13 | 4 | 19 | 14 | -30.0 |
| dream | CF − L2R | live_multiple | 28 | 5 | 39 | 28 | -34.0 |
| dream | NPF − CF | all | 63 | 67 | 11 | 59 | +28.0 |
| dream | NPF − CF | simple_python | 20 | 12 | 4 | 14 | +16.0 |
| dream | NPF − CF | live_simple | 15 | 17 | 2 | 16 | +30.0 |
| dream | NPF − CF | live_multiple | 28 | 38 | 5 | 29 | +33.0 |
| dream | NPF − L2R | all | 121 | 9 | 11 | 59 | -1.0 |
| dream | NPF − L2R | simple_python | 31 | 1 | 2 | 16 | -2.0 |
| dream | NPF − L2R | live_simple | 28 | 4 | 4 | 14 | +0.0 |
| dream | NPF − L2R | live_multiple | 62 | 4 | 5 | 29 | -1.0 |

For example, LLaDA CF−L2R has 57 wins and 12 losses: `(57−12)/200 =22.5 pp`.
Dream CF−L2R has 14 wins and 72 losses: `(14−72)/200 =−29 pp`. These paired counts are
more informative than treating two marginal accuracies as independent binomials.

### 8.3 Individual-arm uncertainty

These are the already saved unadjusted 95% category-stratified bootstrap intervals,
not newly rerun primary bootstraps. They describe the selected category mixture.

| Model | Format | Policy | Scoring route | Accuracy and 95% CI (%) |
| --- | --- | --- | --- | --- |
| llada | python | CF | official Python | 77.5 [71.5, 83.0] |
| llada | python | L2R | official Python | 55.0 [48.0, 61.5] |
| llada | python | NPF | official Python | 74.0 [68.0, 80.0] |
| llada | json | CF | strict JSON + official AST | 74.5 [68.5, 80.5] |
| llada | json | CF | official pipeline | 74.5 [68.5, 80.5] |
| llada | json | L2R | strict JSON + official AST | 80.0 [74.5, 85.5] |
| llada | json | L2R | official pipeline | 79.5 [74.0, 85.0] |
| dream | python | CF | official Python | 37.0 [30.5, 43.5] |
| dream | python | L2R | official Python | 66.0 [59.5, 72.5] |
| dream | python | NPF | official Python | 65.0 [58.5, 71.5] |
| dream | json | CF | strict JSON + official AST | 70.0 [63.5, 76.0] |
| dream | json | CF | official pipeline | 73.0 [67.0, 79.0] |
| dream | json | L2R | strict JSON + official AST | 77.0 [71.0, 82.5] |
| dream | json | L2R | official pipeline | 77.5 [71.5, 83.0] |
| qwen | python | AR | official Python | 80.5 [75.0, 86.0] |
| qwen | json | AR | strict JSON + official AST | 81.5 [76.0, 86.5] |
| qwen | json | AR | official pipeline | 81.0 [75.5, 86.5] |

### 8.4 JSON results and parser disagreements

| Model | Policy | Strict JSON reader + official AST | Unmodified official JSON pipeline |
| --- | --- | --- | --- |
| llada | CF | 74.5% | 74.5% |
| llada | L2R | 80.0% | 79.5% |
| dream | CF | 70.0% | 73.0% |
| dream | L2R | 77.0% | 77.5% |
| qwen | AR | 81.5% | 81.0% |

The table below counts paired route decisions on the **same 200 generated JSON
responses** in each arm. “Strict only” means strict reader+AST accepts while the
unmodified official pipeline rejects; “official only” means the reverse. Both
directions are retained, without relabeling a model response.

| Model | Policy | Both correct | Strict only | Official only | Both wrong |
| --- | --- | --- | --- | --- | --- |
| llada | CF | 149 | 0 | 0 | 51 |
| llada | L2R | 159 | 1 | 0 | 40 |
| dream | CF | 140 | 0 | 6 | 54 |
| dream | L2R | 154 | 0 | 1 | 45 |
| qwen | AR | 162 | 1 | 0 | 37 |

Per-category JSON scores retain both routes:

| Model | Policy | Category | Strict reader + AST | Official pipeline | Questions |
| --- | --- | --- | --- | --- | --- |
| llada | CF | all | 74.5% | 74.5% | 200 |
| llada | CF | simple_python | 82.0% | 82.0% | 50 |
| llada | CF | live_simple | 70.0% | 70.0% | 50 |
| llada | CF | live_multiple | 73.0% | 73.0% | 100 |
| llada | L2R | all | 80.0% | 79.5% | 200 |
| llada | L2R | simple_python | 90.0% | 90.0% | 50 |
| llada | L2R | live_simple | 78.0% | 76.0% | 50 |
| llada | L2R | live_multiple | 76.0% | 76.0% | 100 |
| dream | CF | all | 70.0% | 73.0% | 200 |
| dream | CF | simple_python | 78.0% | 84.0% | 50 |
| dream | CF | live_simple | 66.0% | 70.0% | 50 |
| dream | CF | live_multiple | 68.0% | 69.0% | 100 |
| dream | L2R | all | 77.0% | 77.5% | 200 |
| dream | L2R | simple_python | 82.0% | 82.0% | 50 |
| dream | L2R | live_simple | 72.0% | 74.0% | 50 |
| dream | L2R | live_multiple | 77.0% | 77.0% | 100 |
| qwen | AR | all | 81.5% | 81.0% | 200 |
| qwen | AR | simple_python | 88.0% | 88.0% | 50 |
| qwen | AR | live_simple | 78.0% | 76.0% | 50 |
| qwen | AR | live_multiple | 80.0% | 80.0% | 100 |

The following paired format/policy contrasts were declared secondary. Units are
percentage points and all intervals are unadjusted 95%. The `correct` metric uses
strict JSON+AST for JSON, while `official_pipeline_correct` uses the unmodified
JSON pipeline. Python correctness is the original official route in both cases.

| Model | Contrast | Policy/format | Scoring route | Difference and 95% CI (pp) |
| --- | --- | --- | --- | --- |
| llada | CF-L2R | json | correct | -5.5 [-11.5, +0.5] |
| llada | json-python | CF | correct | -3.0 [-8.0, +1.5] |
| llada | json-python | L2R | correct | +25.0 [+18.5, +31.5] |
| llada | CF-L2R | json | official_pipeline_correct | -5.0 [-11.0, +1.0] |
| llada | json-python | CF | official_pipeline_correct | -3.0 [-8.0, +1.5] |
| llada | json-python | L2R | official_pipeline_correct | +24.5 [+18.0, +31.0] |
| dream | CF-L2R | json | correct | -7.0 [-13.0, -1.5] |
| dream | json-python | CF | correct | +33.0 [+24.5, +41.5] |
| dream | json-python | L2R | correct | +11.0 [+4.0, +18.0] |
| dream | CF-L2R | json | official_pipeline_correct | -4.5 [-10.0, +1.0] |
| dream | json-python | CF | official_pipeline_correct | +36.0 [+27.5, +44.0] |
| dream | json-python | L2R | official_pipeline_correct | +11.5 [+4.5, +18.5] |

A JSON−Python increase can reflect easier serialization, different output
instructions, different EOS behavior or parser tolerance as well as improved value
prediction. These comparisons do not isolate semantic reasoning. There is no native
JSON NPF arm, so no JSON NPF score should be extrapolated from Python NPF.

## 9. Error analysis and what it can support

| Model | Policy | Correct | Parse error | Wrong function | Wrong call count | Argument error |
| --- | --- | --- | --- | --- | --- | --- |
| llada | CF | 155 | 11 | 1 | 6 | 27 |
| llada | L2R | 110 | 17 | 0 | 43 | 30 |
| llada | NPF | 148 | 8 | 7 | 6 | 31 |
| dream | CF | 74 | 42 | 3 | 9 | 72 |
| dream | L2R | 132 | 36 | 2 | 3 | 27 |
| dream | NPF | 130 | 38 | 3 | 1 | 28 |
| qwen | AR | 161 | 5 | 3 | 1 | 30 |

Each row includes all 200 questions. The full category-level error breakdown is in
[native_by_category.csv](tables/native_by_category.csv). Native JSON error classes
there use the strict-reader route, with original-pipeline correctness kept separately.

| Model | Comparison | First-policy wins | Second-policy errors in those wins: parse / count / argument | First-policy losses |
| --- | --- | --- | --- | --- |
| llada | CF − L2R | 57 | 13 / 27 / 17 | 12 |
| llada | NPF − CF | 12 | 5 / 2 / 5 | 19 |
| llada | NPF − L2R | 44 | 9 / 24 / 11 | 6 |
| dream | CF − L2R | 14 | 9 / 0 / 5 | 72 |
| dream | NPF − CF | 67 | 23 / 5 / 39 | 11 |
| dream | NPF − L2R | 9 | 0 / 1 / 8 | 11 |

The paired analysis asks which error the other policy made on the **same** questions
won by the first policy. It is not obtained by subtracting marginal error counts.
For LLaDA, CF's 57 wins over L2R include 27 L2R call-count errors,13 parse errors and 17
argument errors. Dream's 72 L2R wins over CF include 41 CF argument errors,26 parse
errors and 5 call-count errors. The models' advantages therefore involve different
mixtures of response structure and argument behavior.

| Dream Python policy | Argument errors / all questions | Rate | Descriptive 95% CI |
| --- | --- | --- | --- |
| CF | 72/200 | 36.0% | [29.5, 42.5]% |
| L2R | 27/200 | 13.5% | [9.0, 18.5]% |

The Dream CF/L2R argument-error rates 36% and 13.5% use all 200 questions. Their 95%
intervals are new descriptive summaries from saved scores, computed with the
frozen category-stratified source-bootstrap rule. They do not form a new
confirmatory test. The classifier's precedence means these numbers cannot be read
as a complete census of every semantically wrong argument in every malformed output.

Literal examples include successes, an NPF regression, both JSON disagreement
directions, fallback behavior and a question where CF/L2R outcomes reverse across
models. The deterministic illustration rule makes them auditable; it does not make
them representative prevalence estimates.

## 10. NPF boundary behavior, fallbacks and stopping diagnostics

| Model | NPF transitions / 200 | Full L2R fallbacks | Transitions with argument spill |
| --- | --- | --- | --- |
| llada | 197/200 | 3 | 165/197 |
| dream | 169/200 | 31 | 163/169 |

NPF switches in 197/200 LLaDA responses and 169/200 Dream responses. Of those
transitions,165/197 and 163/169 have a boundary token that includes argument characters.
The full-L2R fallback counts are 3 and 31. The whole-response denominator remains 200,
including wrong names, fallback outputs and malformed results.

| Model | Observed subgroup | Questions | Correct | Accuracy | Argument spill | Prefix tokens median/max |
| --- | --- | --- | --- | --- | --- | --- |
| llada | transition | 197 | 148 | 75.1% | 165 | 7/12 |
| llada | fallback | 3 | 0 | 0.0% | 0 | — |
| dream | transition | 169 | 130 | 76.9% | 163 | 6/12 |
| dream | fallback | 31 | 0 | 0.0% | 0 | — |

These transition/fallback subgroup accuracies are **post-treatment descriptive
associations**. Which questions trigger a transition depends on the generated text;
the subgroups are not randomized or a second paired treatment comparison. Do not
claim that forcing a transition would cause the subgroup accuracy difference.

Every observed fallback is incorrect in this sample. Reporting only transitioned
outputs would raise the apparent NPF accuracies to 148/197 and 130/169 while
discarding its failures. The official study accuracies remain 148/200 (74%) and
130/200 (65%); the transition-only figures are not substitute headline scores.

### 10.1 Visible length is not the computation budget

| Model | Format | Policy | Prompt median/max tokens | Visible median/P95/max tokens | Near boundary ≥368 |
| --- | --- | --- | --- | --- | --- |
| llada | python | CF | 724/2941 | 20/48.05/382 | 1 |
| llada | python | L2R | 724/2941 | 28.5/382/383 | 15 |
| llada | python | NPF | 724/2941 | 23/51.05/382 | 3 |
| llada | json | CF | 741/2958 | 33/59.15/382 | 4 |
| llada | json | L2R | 741/2958 | 60/147.2/383 | 6 |
| dream | python | CF | 657/2636 | 20/47/80 | 0 |
| dream | python | L2R | 657/2636 | 23/55.2/142 | 0 |
| dream | python | NPF | 657/2636 | 21/50.05/128 | 0 |
| dream | json | CF | 675/2654 | 32/58.05/140 | 0 |
| dream | json | L2R | 675/2654 | 28/59.4/383 | 1 |
| qwen | python | AR | 657/2636 | 22/50/199 | 0 |
| qwen | json | AR | 675/2654 | 29/56/237 | 0 |

Visible length counts tokens before the earliest final EOS, excluding that EOS.
Near-boundary means EOS position≥368, the inspection flag fixed before main.
All native responses have an EOS; some visible responses can still contain repeated
or incomplete calls. The flag does not diagnose truncation by itself.

The first EOS **commit step** is different from the final EOS **output position**.
Commit steps are zero-based below. A CF EOS at step 0 can be validly committed far
to the right of the intended response while earlier text is still masked.

| Model | Format | Policy | EOS committed at step 0 /200 | First EOS commit median [min,max] |
| --- | --- | --- | --- | --- |
| llada | python | CF | 200 | 0 [0,0] |
| llada | python | L2R | 0 | 28.5 [9,383] |
| llada | python | NPF | 0 | 7 [3,62] |
| llada | json | CF | 200 | 0 [0,0] |
| llada | json | L2R | 0 | 60 [27,383] |
| dream | python | CF | 200 | 0 [0,0] |
| dream | python | L2R | 0 | 23 [8,142] |
| dream | python | NPF | 0 | 7 [3,128] |
| dream | json | CF | 180 | 0 [0,22] |
| dream | json | L2R | 0 | 28 [15,383] |

This distinction explains why the main protocol fills the whole canvas before
cropping. It does not prove that 384 is optimal or that EOS handling explains every
accuracy difference. A stopping/budget study would need a separate frozen design;
main was not retuned after inspecting outputs. AR's natural-EOS behavior also
prevents interpreting the current accuracy reference as an equal-compute comparison.

## 11. Runtime, hardware and reproducibility

| Model | Format | Policy | Mean s | Median s | P95 s | Summed decode h |
| --- | --- | --- | --- | --- | --- | --- |
| llada | python | CF | 91.98 | 81.72 | 156.73 | 5.11 |
| llada | python | L2R | 91.98 | 81.71 | 156.70 | 5.11 |
| llada | python | NPF | 92.00 | 81.74 | 156.71 | 5.11 |
| llada | json | CF | 93.22 | 82.25 | 161.76 | 5.18 |
| llada | json | L2R | 93.21 | 82.27 | 161.78 | 5.18 |
| dream | python | CF | 108.60 | 99.58 | 214.30 | 6.03 |
| dream | python | L2R | 108.59 | 99.60 | 214.24 | 6.03 |
| dream | python | NPF | 108.63 | 99.57 | 214.29 | 6.03 |
| dream | json | CF | 110.61 | 99.62 | 213.70 | 6.14 |
| dream | json | L2R | 110.60 | 99.59 | 213.73 | 6.14 |
| qwen | python | AR | 0.95 | 0.69 | 1.50 | 0.05 |
| qwen | json | AR | 0.97 | 0.86 | 1.61 | 0.05 |

These are measured saved **per-completion decoder times**, summarized without
filtering failed predictions or discarding warm first examples. They are descriptive
and include the fixed 384-pass diffusion work even when the visible response is short.
The timer begins after chat-template tokenization and outside model loading; it
does not measure end-to-end application latency or official CPU evaluation time.
There is no preregistered speed or energy benchmark.

Across all native arms, summed recorded decode time is **56.19 hours**.
Do not divide this by eight and call it measured wall time: model shards have
unequal workloads, workers run on separate hosts, and setup/recovery/idle time differs.

| Model | Shard | Completions | Attempts | Worker elapsed h | Host | GPU |
| --- | --- | --- | --- | --- | --- | --- |
| llada | 0 | 335 | 1 | 8.51 | rosetta7.csail.mit.edu | NVIDIA RTX A6000 |
| llada | 1 | 335 | 1 | 8.77 | rosetta7.csail.mit.edu | NVIDIA RTX A6000 |
| llada | 2 | 330 | 1 | 8.77 | rosetta7.csail.mit.edu | NVIDIA RTX A6000 |
| dream | 0 | 250 | 1 | 7.35 | rosetta7.csail.mit.edu | NVIDIA RTX A6000 |
| dream | 1 | 250 | 1 | 7.46 | rosetta7.csail.mit.edu | NVIDIA RTX A6000 |
| dream | 2 | 250 | 1 | 8.17 | rosetta7.csail.mit.edu | NVIDIA RTX A6000 |
| dream | 3 | 250 | 1 | 7.89 | rosetta7.csail.mit.edu | NVIDIA RTX A6000 |
| qwen | 0 | 400 | 1 | 0.20 | rosetta7.csail.mit.edu | NVIDIA RTX A6000 |

Worker attempts sum to **57.11 worker-hours**, including their loading and
attempt bookkeeping intervals. This is a different quantity from summed decoder
time. The workers are 3 LLaDA shards (335/335/330 completions),4 Dream shards
(250 each) and 1 Qwen shard (400 completions). This is independent inference, not DDP
and not model parallelism. All recorded native GPUs are NVIDIA RTX A6000, with
bf16 models, Torch 2.5.1+cu121, Transformers 4.46.3 and CUDA runtime 12.1.

Controlled main used four source shards/model,2,400 decodes/worker, also on A6000s.
Two Dream workers were recovered after CUDA failures with saved predictions
preserved. The completion audits distinguish execution recovery from changing an
experimental design. Recovery does not authorize rerunning an unfavorable response.

The source checkout is `fee38d30cef8b3380afd3cfd826ed60450bb2dfa`, with uncommitted experiment code. A git
commit alone is insufficient to identify this study. Use the scientific freezes:

- Controlled: `0d354f4f96473319e0b88377f52f3ede0b20d355859d539eef8100761fec2e45`.
- Native: `cbc1ebbfb0629769952f340732c259baa4c8d8f3c366936d64429aea19f0d161`.

The evaluator is BFCL 2026.3.23 with NumPy 1.26.4. Reporting can use a different
NumPy version without recomputing the frozen primary analyses; the report records
its own environment and identifies any new descriptive calculations separately.
Main scoring validates the pinned package Python files and source/answer hashes.
The report rebuild verifies saved raw trace/state hashes, estimates, exact paired
tests, all original answer files used for examples, local links, table counts and
archived bundle hashes. Existing figure bytes are preserved.

## 12. Development versus main: what changed in the evidence

| Model | Policy | Dev correct /50 | Main correct /200 |
| --- | --- | --- | --- |
| llada | CF | 34/50 (68.0%) | 155/200 (77.5%) |
| llada | L2R | 23/50 (46.0%) | 110/200 (55.0%) |
| llada | NPF | 37/50 (74.0%) | 148/200 (74.0%) |
| dream | CF | 26/50 (52.0%) | 74/200 (37.0%) |
| dream | L2R | 30/50 (60.0%) | 132/200 (66.0%) |
| dream | NPF | 35/50 (70.0%) | 130/200 (65.0%) |
| qwen | AR | 38/50 (76.0%) | 161/200 (80.5%) |

These are separate source-grouped samples with different category mixtures
(dev 20%/20%/60%; main 25%/25%/50%). Differences across these rows are not a randomized
dev-versus-main treatment effect or a measure of training progress. No model was
trained between them. In particular, favorable dev NPF results motivated a held-out
test; the held-out comparisons provide the conclusion to use in the paper.

The fixed test sample has 200 questions and one generation per policy/format/model.
Large effects are well resolved here; a few-point difference may remain uncertain.
Adding development questions after seeing main scores would change both the target
sample and the preregistered inference. More data or seeds can be future work, but
should not be pooled silently into this completed main study.

## 13. Claims that are ready, and claims that need new evidence

| Wording supported now | Evidence | Boundary |
|---|---|---|
| Forced prerequisite-first order has a larger benefit on two-hop than one-hop argument completion | Two positive adjusted controlled-main intervals | One trading API scaffold, fixed value types, new states from a shared vocabulary |
| Native function-call accuracy depends strongly on commitment order in the tested models | Four corrected Python comparisons reject | Two checkpoints, fixed 384-pass protocol and selected category mixture |
| The CF/L2R direction reverses across the two model checkpoints in Python | +22.5 pp LLaDA; −29 pp Dream | Not a population-level model-architecture interaction test |
| NPF is a deployable predicted-prefix heuristic without gold boundaries | Frozen decoder and raw traces | Argument spill and wrong-name transitions prevent a pure function-name interpretation |
| NPF has mixed held-out evidence rather than a universal improvement | All six primary contrasts, including two inconclusive ones | No equivalence/noninferiority conclusion against the stronger baseline |
| Representation and parsing are material to reported accuracy | Both JSON routes and paired format contrasts | Does not isolate reasoning from serialization/stopping |
| Several DF errors match local distractors | Wrong-price copy counts and literal traces | A distractor intervention is still needed to identify the cause |

The completed data do not establish a universal optimal order, an NPF win over
every baseline, stateful dependent-tool-chain success, full-leaderboard superiority,
training improvements, or an equal-compute advantage over Qwen. They also do not
establish that confidence order cleanly separates dependency role from output slot,
input location or field identity; the earlier RQ1 limitations remain relevant.

For a bounded course paper, no additional experiment is required merely to report
these completed findings. Before publication as a broader research claim, useful
extensions include a separately frozen EOS/length intervention, counterfactual
historical-price perturbations, more API families and an official stateful multi-turn
loop. These are potential extensions, not results already obtained.

## 14. Artifact map and writing workflow

| Need while writing | Artifact |
|---|---|
| Concise scientific narrative and all six primary comparisons | [report.md](report.md) |
| Exact model inputs, original accepted answers, whole saved responses | [examples.md](examples.md), [bfcl_examples.json](bfcl_examples.json) |
| Controlled main method and original frozen analysis | [protocol](../../experiments/bfcl/final_stage/main/PREREG.md), [summary](../bfcl_final/main_v1/main-summary.json) |
| Native method and original frozen analysis | [protocol](../../experiments/bfcl/final_stage/native_main/PREREG.md), [summary](../bfcl_final/native_main_v1/main_summary.json) |
| Per-category accuracy/errors | [native_by_category.csv](tables/native_by_category.csv) |
| Paired question outcomes with both-correct/both-wrong ties | [native_paired_outcomes.csv](tables/native_paired_outcomes.csv) |
| Exact JSON route disagreements | [native_json_disagreements.csv](tables/native_json_disagreements.csv) |
| Decoder times, prompt/output lengths and EOS behavior | [runtime/length CSV](tables/native_runtime_lengths.csv), [EOS CSV](tables/native_first_eos.csv) |
| NPF transition/fallback subgroups | [native_npf_subgroups.csv](tables/native_npf_subgroups.csv) |
| Controlled input/output-layout counts | [controlled_layouts.csv](tables/controlled_layouts.csv) |
| Source groups and candidate-function counts | [native_question_catalog.csv](tables/native_question_catalog.csv) |
| Draft abstract, section plan, poster text and figure captions | [paper_poster_guide.md](paper_poster_guide.md) |
| Citation metadata | [references.bib](references.bib) |
| Machine-readable details and input/code hashes | [diagnostics.json](diagnostics.json), [validation.json](validation.json) |

Use full precision from CSV/JSON when making a new table. Round percentages or
percentage-point effects at presentation time, and keep those units distinct from
normalized ranks, log-worth coefficients and conditional error-copy shares. Every
headline should identify its population, denominator, scoring route and inferential
status. That discipline is more useful than adding undocumented decimal places.
