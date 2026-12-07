# Generation order in diffusion tool calling

This is the current methods-and-results bundle for the NLP course final report.
It combines earlier synthetic investigations with two completed fresh main studies,
while keeping their samples, protocols and statistical conclusions separate. All
numbers come from saved outputs and analyses. Rebuilding this bundle launches no
model generations, changes no scientific freeze and regenerates no figures.

For a nontechnical introduction, start with [background.md](../../docs/background.md).
The [BFCL appendix](bfcl_details.md) contains the full sampling, prompting, decoding,
scoring and statistical procedures, every category, paired contingency tables and
runtime/EOS diagnostics. [examples.md](examples.md) shows full original prompts,
accepted answers and literal saved responses. [paper_poster_guide.md](paper_poster_guide.md)
provides a draft abstract, writing plan, figure captions and accessible explanations.

## 1. Main conclusion

Committing prerequisite values first improves dependent prediction in our controlled
tasks. When generating complete native tool calls, the best schedule depends on the
model and output representation. Predicting the function prefix first helps against
some baselines, but does not consistently improve over both CF and L2R.

The strongest controlled evidence is the positive two-hop-specific PF benefit in
both models on 400 fresh states. Native evaluation establishes substantial order
effects on 200 original BFCL questions, including opposite CF-versus-L2R directions
in Python for LLaDA and Dream. Error patterns implicate call serialization and
argument prediction; they do not by themselves identify a universal reasoning mechanism.

## 2. Questions and terminology

The report addresses two principal questions:

1. Does committing a prerequisite value before a dependent value improve accuracy
   more on two-hop tasks than on matched one-hop controls?
2. How do confidence-first, left-to-right and predicted-name-prefix-first schedules
   compare when generating entire original BFCL responses?

The earlier role/position study supplies supporting evidence, retaining its original
preregistered analyses and documented design limitations. Those limitations
prevent a clean general conclusion that CF order reflects dependency role rather
than input location, output position or field identity.

| Policy | Operational definition | Where used |
|---|---|---|
| CF | Commit the most confident remaining masked position | All studies |
| PF | Finish the known prerequisite field, then the dependent; CF within a field | Controlled tasks |
| DF | Finish the dependent field, then the prerequisite; CF within a field | Controlled tasks |
| L2R | Commit output positions from left to right | Native BFCL and earlier controls |
| NPF | Generate a model-predicted function prefix left to right through a recognizable `(`, then use CF | Native Python only |

Commitment is immutable. PF/DF are interventions using known field roles in a
fixed task. NPF uses no gold function name, argument boundary or correctness feedback.
PF and NPF therefore test different interventions and should not share a label.

## 3. Evidence and experimental design

| Study | Independent units | Output/task | Purpose |
|---|---|---|---|
| RQ1, Exp 4 and Stage 3 | Source tables; counts vary by arm | Masked fields in synthetic lookup tasks | Role/position investigation and PF–DF tests across value lengths |
| Fresh BFCL-derived pilot/calibration | 8 pilot states, then 24 calibration states | Scaffolded `place_order` argument completion | Harness validation and prespecified difficulty selection |
| Fresh controlled main | Same 400 new states across both models; 19,200 decodes total | 32 rows per table, matched hops and four layouts, PF/DF/CF | Confirmatory dependency-sensitive contrast |
| Native development | Same 50 original questions across models; 600 completions | Entire Python/JSON responses | Validate decoding, scoring, output budget and runtime |
| Native held-out main | Same 200 reserved original questions across models; 2,400 completions | Entire Python/JSON responses; fresh Qwen reference | Confirmatory native Python policy comparisons |

Decodes, layouts and policies are repeated measurements, not additional independent
samples. The controlled main has 400 source clusters, not 19,200 independent items.
The native main has 200 source groups, not 2,400 independent questions. Development
and test observations are never pooled. The archived BFCL realism check is excluded
from the fresh BFCL evidence and all headline native tables here.

### 3.1 Fresh controlled task

The two-hop task follows historical order ID → stock symbol → current quote. The
target call is `place_order(order_type="Buy", symbol=…, price=…, amount=1)`.
Historical order prices are distractors. The matched one-hop task materializes the
order/current-quote join, making both answers directly available; a second table
contains volume filler. The gold call is the same, and the current-price answer
occurs exactly once in either prompt. Input-table order and output-field order are
counterbalanced. Models read serialized snapshots; the real BFCL simulator validates
the states and gold executions, rather than providing an interactive model tool loop.

The scaffold supplies the function, constants and punctuation. Both answer fields
start masked, with two symbol slots and six price slots, so each decode makes eight
full forward passes. The invented symbol pool and value formats are fixed before
test generation. This is a test of unseen states/compositions using a shared fixed
vocabulary, not unseen stock names. There are eight target-position strata with 50
main sources each. The 32-row size is the smallest qualifying size under the rule
fixed before the 16/32/64-row calibration; the larger observed 64-row gaps did not
override that rule. The 400-source budget was selected before main generation.

### 3.2 Native BFCL task

The native study preserves original user requests, candidate functions and official
format-specific prompts. The 200 questions were reserved before development: 50
`simple_python`, 50 `live_simple`, and 100 `live_multiple`, one question per
conservative source group. Development and historically exposed related groups are
excluded. This fixed 25%/25%/50% mixture is the study target, not a leaderboard aggregate.

LLaDA and Dream each generate Python CF/L2R/NPF and JSON CF/L2R responses. A fresh
Qwen2.5-7B-Instruct reference generates both formats autoregressively. No function
name, syntax scaffold, argument span or per-question gold length is supplied.
Each diffusion decode fills all 384 output slots in 384 passes, then crops at the
earliest EOS by final output position. AR uses cached greedy generation with a
384-new-token maximum and natural EOS. It is an accuracy reference with different
architecture and compute, not an equal-compute schedule comparison.

All compared diffusion arms use greedy full-vocabulary decoding except mask, one
token per full forward pass, batch one, bf16 and no KV cache. Actual GPUs in the
fresh studies were NVIDIA RTX A6000. All native responses contain EOS; EOS presence
alone does not establish appropriate call count or adequate stopping behavior.

The native grid comprises 2,000 diffusion responses and 400 AR responses. Thus it
contains 768,000 full diffusion forwards, in addition to the AR model's cached
generation. “384 tokens” describes the diffusion canvas and pass budget, not the
number of visible tokens in every scored call. Each policy's visible length is
determined only after the full canvas has been filled.

### 3.3 Exact native intervention and sample construction

CF selects the masked position whose most probable non-mask token has the largest
softmax probability. L2R selects the leftmost remaining position. NPF begins L2R
until the jointly decoded prefix matches an identifier/dotted function name and an
opening parenthesis; it then uses CF. It never checks that the predicted name is
gold-correct. If recognition never succeeds, it stays L2R. Its boundary token may
also contain argument characters. All committed tokens are immutable, so prefix
mistakes remain visible to later steps.

Dream's logits are aligned by one position, and it uses the pinned math-attention
path. Token ties choose the lowest vocabulary index; position ties follow a fixed
question/format seed. Each condition has one saved greedy completion, not multiple
independent decoder-seed repetitions. The main change within a checkpoint is the
commitment policy, under the same output budget and prompt format.

The split groups related original requests by normalized text, value-substituted
templates, exact toolsets and category-local live function-document identity. It
excludes historically exposed groups and preserves one question per selected
component. All three tokenizers and both formats must fit the shared context check;
questions/functions are never truncated. The official prompt formatter supplies
the format-specific function documentation, while original entries and evaluation
schemas remain in the frozen packet. Grouping reduces known local exposure but
does not guarantee removal of every paraphrase or pretraining overlap.

### 3.4 Scoring and inference

Controlled primary correctness is the dependent numeric price. The model-specific
primary contrast is `(PF − DF)two-hop − (PF − DF)one-hop`, averaging four layouts
within each source. The frozen analysis uses 10,000 paired source-cluster bootstrap
replicates within anchor-position strata, with descriptive 95% CIs and 97.5% CIs
adjusted for two primary model contrasts. Complete-call scores agree with the
official AST checker on all 19,200 controlled responses.

Native Python uses the unmodified official parser and AST checker. The six primary
comparisons are CF−L2R, NPF−CF and NPF−L2R within each diffusion model. Report paired
wins/losses, two-sided exact McNemar/binomial p-values, Bonferroni-adjusted p-values
for the family of six, and 100,000 paired source-bootstrap replicates within the
50/50/100 category strata. The adjusted exact test defines the rejection decision;
95% and approximate 99.1667% adjusted bootstrap CIs accompany it. Neither a non-rejection
nor an interval crossing zero establishes equivalence.

JSON has two predeclared routes: a strict complete JSON reader plus official AST
checker, and the unchanged official JSON parser/checker pipeline. A pinned parser
issue with nested structures was found before generation. The routes also differ
in tolerance, so one score need not dominate the other. Both are retained. There
is no output repair or first-call extraction. Checker exceptions are harness
failures, not model errors. Every native error rate uses all 200 questions in its arm.

Native overall accuracy is question-weighted under the fixed 25%/25%/50% category
mixture, not a three-category macro average or complete leaderboard aggregate.
The native AST outcome measures acceptance of call structures/arguments; it does
not execute a model-controlled external tool session. A returned `parse_valid`
flag means the adapter produced its required structure, which need not be identical
to grammatical validity of the entire raw Python text.

## 4. Fresh controlled main results

The primary interaction is positive for both models, with both adjusted intervals
above zero under the prespecified criterion. Units below are percentage points.

| Model | Interaction (pp) | 95% CI | Adjusted 97.5% CI |
| --- | --- | --- | --- |
| llada | +4.31 | [3.00, 5.69] | [2.81, 5.94] |
| dream | +6.00 | [4.56, 7.56] | [4.38, 7.75] |

Underlying dependent-price accuracies are:

| Model | Task | PF | DF | CF |
| --- | --- | --- | --- | --- |
| llada | one-hop control | 100.00% | 100.00% | 100.00% |
| llada | two-hop | 100.00% | 95.69% | 100.00% |
| dream | one-hop control | 99.94% | 99.88% | 99.81% |
| dream | two-hop | 100.00% | 93.94% | 99.94% |

Full-call accuracies equal dependent-price accuracies in these cells. The controls
are at or near ceiling, while forced DF introduces errors on the two-hop task.
The effect sizes apply to this API family, difficulty and scaffold; they should not
be pooled with the larger effects in the earlier arbitrary-token synthetic tasks.

### 4.1 Wrong dependent values and CF behavior

Among all wrong-price two-hop DF responses, the following copy the target order's
historical price rather than its current quote:

| Model | Wrong two-hop DF prices | Historical-price copies | Share |
| --- | --- | --- | --- |
| llada | 69 | 69 | 100.0% |
| dream | 97 | 72 | 74.2% |

All these wrong prices are numeric. Dream has 25 wrong-price cases with an incorrect
symbol as well; LLaDA has none. The historical-price pattern is descriptive evidence
consistent with a local distractor shortcut. A counterfactual distractor intervention
would be needed for a stronger causal mechanism claim.

Successful CF does not necessarily complete one field before touching the other.
For the 1,600 two-hop CF responses/model, whole-field commitment patterns are:

| Model | Complete prerequisite first | Complete dependent first | Interleaved |
| --- | --- | --- | --- |
| llada | 47 | 1 | 1552 |
| dream | 101 | 73 | 1426 |

“Prerequisite first” here requires every prerequisite token to precede every dependent
token; “interleaved” means neither field is entirely first. This differs from mean
field-rank measures in RQ1. High CF accuracy with frequent interleaving rules out
describing successful CF as simply executing the strict PF schedule.

## 5. Native held-out main results

### 5.1 Python accuracy and primary comparisons

| Model | CF | L2R | NPF |
| --- | --- | --- | --- |
| llada | 77.5% | 55.0% | 74.0% |
| dream | 37.0% | 66.0% | 65.0% |

The fresh Qwen AR reference scores **80.5%** in Python. That reference is
descriptive; no primary significance claim against a diffusion model is made.

| Model | First − second | Difference (pp) | Wins/losses | 95% CI | Adjusted CI | Adjusted exact p |
| --- | --- | --- | --- | --- | --- | --- |
| llada | CF-L2R | +22.5 | 57/12 | [15.0, 30.0] | [12.5, 32.5] | 2.25e-07 |
| llada | NPF-CF | -3.5 | 12/19 | [-9.0, 2.0] | [-11.0, 4.0] | 1 |
| llada | NPF-L2R | +19.0 | 44/6 | [12.5, 25.5] | [10.5, 28.0] | 1.95e-07 |
| dream | CF-L2R | -29.0 | 14/72 | [-37.0, -21.0] | [-40.0, -18.0] | 8.67e-10 |
| dream | NPF-CF | +28.0 | 67/11 | [20.5, 35.5] | [17.5, 38.5] | 3.67e-10 |
| dream | NPF-L2R | -1.0 | 9/11 | [-5.5, 3.5] | [-7.0, 5.0] | 1 |

Adjusted CIs above have 99.1667% coverage. Four comparisons reject after correction:
LLaDA CF and NPF outperform L2R; Dream L2R and NPF outperform CF. LLaDA NPF−CF
and Dream NPF−L2R are inconclusive. NPF is not established as a consistent improvement
over both baselines. The observed CF−L2R advantage has opposite signs across models.

The same outcomes broken down by category are below. Each task contributes once
to its category and to the overall row; these are descriptive subgroups, not extra
confirmatory tests. All three policies for a model see the same questions.

| Model | Policy | simple_python /50 | live_simple /50 | live_multiple /100 | Overall /200 |
| --- | --- | --- | --- | --- | --- |
| llada | CF | 45/50 (90.0%) | 39/50 (78.0%) | 71/100 (71.0%) | 155/200 (77.5%) |
| llada | L2R | 36/50 (72.0%) | 28/50 (56.0%) | 46/100 (46.0%) | 110/200 (55.0%) |
| llada | NPF | 43/50 (86.0%) | 37/50 (74.0%) | 68/100 (68.0%) | 148/200 (74.0%) |
| dream | CF | 24/50 (48.0%) | 17/50 (34.0%) | 33/100 (33.0%) | 74/200 (37.0%) |
| dream | L2R | 33/50 (66.0%) | 32/50 (64.0%) | 67/100 (67.0%) | 132/200 (66.0%) |
| dream | NPF | 32/50 (64.0%) | 32/50 (64.0%) | 66/100 (66.0%) | 130/200 (65.0%) |
| qwen | AR | 45/50 (90.0%) | 39/50 (78.0%) | 77/100 (77.0%) | 161/200 (80.5%) |

The CF−L2R point-estimate direction is the same within each selected category:
LLaDA's gaps are +18/+22/+25 pp, and Dream's are −18/−30/−34 pp
(`simple_python`/`live_simple`/`live_multiple`). Thus the aggregate reversal is not
explained solely by combining these three categories. These subgroup point estimates
do not establish separate category-level significance claims.

The [paired contingency table](tables/native_paired_outcomes.csv) includes both
success/failure ties and every category. For example, the LLaDA aggregate effect
is `(57 wins − 12 losses)/200 = 22.5 pp`, while Dream is `(14−72)/200 = −29 pp`.
Those are paired question-level effects, not independent-sample comparisons.

### 5.2 Output representation

| Model | Policy | Strict JSON reader + official AST | Unmodified official JSON pipeline |
| --- | --- | --- | --- |
| llada | CF | 74.5% | 74.5% |
| llada | L2R | 80.0% | 79.5% |
| dream | CF | 70.0% | 73.0% |
| dream | L2R | 77.0% | 77.5% |
| qwen | AR | 81.5% | 81.0% |

These comparisons are secondary. For example, LLaDA L2R increases from 55% in
Python to 80% under strict JSON, and Dream CF from 37% to 70%. Changing representation
also changes serialization demands and parsing, so such differences do not isolate
an improvement in semantic reasoning. LLaDA's strict-JSON CF−L2R point estimate is
−5.5 pp, with its 95% CI crossing zero. Dream's JSON CF−L2R interval depends on the
scoring route: strict-reader and original-pipeline results must both remain visible.

Route disagreement counts on the same generated responses make that qualification
concrete. Each row sums to 200; “strict only” and “official only” preserve both
directions rather than assuming one route is always more permissive.

| Model | Policy | Both correct | Strict only | Official only | Both wrong |
| --- | --- | --- | --- | --- | --- |
| llada | CF | 149 | 0 | 0 | 51 |
| llada | L2R | 159 | 1 | 0 | 40 |
| dream | CF | 140 | 0 | 6 | 54 |
| dream | L2R | 154 | 0 | 1 | 45 |
| qwen | AR | 162 | 1 | 0 | 37 |

Full per-category JSON accuracies, individual-arm confidence intervals and every
saved secondary Python/JSON contrast are in [bfcl_details.md](bfcl_details.md).

### 5.3 Error patterns

Python error counts below each sum to 200 with the correct column:

| Model | Policy | Correct | Parse error | Wrong function | Wrong call count | Argument error |
| --- | --- | --- | --- | --- | --- | --- |
| llada | CF | 155 | 11 | 1 | 6 | 27 |
| llada | L2R | 110 | 17 | 0 | 43 | 30 |
| llada | NPF | 148 | 8 | 7 | 6 | 31 |
| dream | CF | 74 | 42 | 3 | 9 | 72 |
| dream | L2R | 132 | 36 | 2 | 3 | 27 |
| dream | NPF | 130 | 38 | 3 | 1 | 28 |
| qwen | AR | 161 | 5 | 3 | 1 | 30 |

The two main models exhibit different failure patterns. To avoid attributing a
marginal error-count difference directly to paired accuracy gains, the table below
conditions on actual paired wins. Entries list the other policy's checker errors
on the same questions. Wrong-function counts, when present, are available in
[diagnostics.json](diagnostics.json) and the CSV table.

| Model | Comparison | First-policy wins | Second-policy errors in those wins: parse / count / argument | First-policy losses |
| --- | --- | --- | --- | --- |
| llada | CF − L2R | 57 | 13 / 27 / 17 | 12 |
| llada | NPF − CF | 12 | 5 / 2 / 5 | 19 |
| llada | NPF − L2R | 44 | 9 / 24 / 11 | 6 |
| dream | CF − L2R | 14 | 9 / 0 / 5 | 72 |
| dream | NPF − CF | 67 | 23 / 5 / 39 | 11 |
| dream | NPF − L2R | 9 | 0 / 1 / 8 | 11 |

For LLaDA CF versus L2R, 27 of the 57 wins involve L2R wrong-call-count failures,
13 parse failures and 17 argument failures. For Dream, L2R's 72 wins over CF comprise
41 CF argument failures, 26 parse failures and five wrong-call-count failures.
Thus native differences are not accurately summarized as a single universal failure
mechanism. Checker categories have precedence and can conceal simultaneous mistakes.

The fresh native Dream argument-error rates are:

| Dream Python policy | Argument errors / all questions | Rate | Descriptive 95% CI |
| --- | --- | --- | --- |
| CF | 72/200 | 36.0% | [29.5, 42.5]% |
| L2R | 27/200 | 13.5% | [9.0, 18.5]% |

These 95% intervals are newly computed descriptive category-stratified source
bootstrap summaries of existing scores, using the frozen native seed/resampling
rule. They are not additional confirmatory tests. Their denominator is all 200
questions, including parse and function-selection failures. They are distinct from
the archived 400-item BFCL diagnostic that occupied the earlier report bundle.

NPF boundaries are also important for interpretation:

| Model | NPF transitions / 200 | Full L2R fallbacks | Transitions with argument spill |
| --- | --- | --- | --- |
| llada | 197/200 | 3 | 165/197 |
| dream | 169/200 | 31 | 163/169 |

A token can contain `(` plus initial argument characters, so NPF does not isolate
function-name characters alone. Fallbacks remain in the full denominator. Native
EOS and boundary diagnostics are in the [source summary](../bfcl_final/native_main_v1/main_summary.json);
complete extra calls should not all be labeled truncation. Literal paired examples,
including an NPF regression, are in [examples.md](examples.md).

### 5.4 Stopping, length and measured runtime

The output-length and timing diagnostics below use the full saved grid. Visible
length counts tokens before final EOS, while the native diffusion pass budget is
always 384. “Near boundary” means final EOS position at least 368, the flag fixed
before main generation; it is not by itself proof of truncation.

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

CF can commit EOS early in the **generation sequence** at a later **output position**.
The appendix reports that first-EOS commitment step separately. This is why main
decoding does not stop when a CF EOS first appears. NPF switch/fallback subgroup
accuracies are also reported there as descriptive, generated-text-dependent groups.
They are not a randomized comparison of “successful prefix recognition” treatments.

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

These times describe the recorded decoder calls and include warm first examples;
they exclude model loading and official scoring. Model/tokenizer differences and
the AR cache prevent an equal-compute or architecture-isolating speed claim. Worker
elapsed times, hardware/software versions and output-budget details are retained
in the [BFCL appendix](bfcl_details.md), with full-precision CSV exports.

## 6. Earlier synthetic evidence

These experiments are retained as separate supporting studies. They use different
table sizes, value distributions, hardware in some stages, and task/output templates
from the fresh API-derived main. Their effect sizes are not directly comparable.

### 6.1 Exp 4 and multi-token Stage 3

All effects below are dependent-field accuracy differences in percentage points,
with 95% source-clustered intervals.

| Study | Model | Value tokens | Rows | Sources | PF−DF two-hop (pp) | PF−DF control (pp) | Interaction (pp) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Exp 4 | llada | 1 | 128 | 100 | +54.5 [+49.7, +59.2] | -1.0 [-2.8, +0.5] | +55.5 [+50.7, +60.2] |
| Exp 4 | dream | 1 | 16 | 200 | +14.9 [+11.8, +18.1] | +8.6 [+6.0, +11.2] | +6.2 [+2.4, +10.2] |
| Stage 3 | llada | 2 | 64 | 100 | +42.8 [+38.5, +46.8] | +0.2 [+0.0, +0.8] | +42.5 [+38.2, +46.8] |
| Stage 3 | llada | 3 | 64 | 100 | +42.0 [+37.0, +47.0] | +0.0 [+0.0, +0.0] | +42.0 [+37.0, +47.0] |
| Stage 3 | dream | 2 | 16 | 100 | +3.2 [+1.2, +5.8] | +0.2 [-2.2, +2.5] | +3.0 [+0.0, +6.2] |
| Stage 3 | dream | 3 | 16 | 100 | +14.5 [+10.0, +19.2] | +1.5 [-1.2, +4.2] | +13.0 [+7.5, +18.8] |

The two-hop-specific PF effect is supported in five of the six model/value-length
settings; Dream at two tokens has a hop-by-order interaction CI touching zero.
Dream's Exp 4 calibration selected 16 rows with 96% dev two-hop accuracy, outside
the intended 40–80% band, so its gap is ceiling-constrained. Exp 4 and Stage 3 used
V2 without a successful Phase 1.5 format gate. These deviations must remain disclosed;
the later fresh calibration is not a retroactive correction to those protocols.

Stage 3's same-GPU-type rerun reproduces all 9,600 original rows' commitment sequences
and probabilities. This is fixed-stack reproducibility, not evidence of invariance
across GPU architectures; the earlier equivalence audit found near-tie sensitivity.

### 6.2 RQ1: role and position remain distinct questions

At eight rows, the original two-field CF study reports the following normalized
field-rank contrasts (not accuracy percentage points):

| Model | Position: right − left | Role: dependent − prerequisite |
| --- | --- | --- |
| llada | +0.013 [-0.018, +0.043] | +0.568 [+0.505, +0.630] |
| dream | -0.052 [-0.090, -0.015] | +0.378 [+0.318, +0.440] |

Dependent fields tend to be committed later in this study, while output-position
effects are smaller and vary across settings. The two-field role×position interaction
is structurally unidentifiable because the two field ranks sum to a constant.
Its zero estimate is not evidence that the interaction is absent in general.

The three-field follow-up permits additional interactions, but its control also
shows role-label effects, and input location remains confounded with those labels:

| Arm | Two-hop role × slot DiD | One-hop control DiD | Two-hop PL interaction |
| --- | --- | --- | --- |
| llada main-n8 | +0.063 [+0.017, +0.109] | +0.189 [+0.148, +0.231] | -0.015 [-0.179, +0.149] |
| dream main-n8 | -0.045 [-0.085, -0.006] | +0.021 [-0.025, +0.068] | -0.174 [-0.325, -0.029] |
| llada main-n128 | +0.175 [+0.105, +0.245] | +0.195 [+0.145, +0.250] | +0.295 [-0.136, +0.681] |

The DiD columns are differences in the probability of preceding reference field `h`;
the PL column is an interaction in log-worth. These are different estimands, and
neither column is an accuracy difference.

The original model-free POS measure has a documented reference-slot contamination;
the source decisions and Plackett–Luce analysis should be cited when discussing it.
These results do not justify a universal claim that dependency role determines CF
order independently of field identity or evidence location.

### 6.3 Previously requested Exp 4 diagnostics

Recomputed target-row `h` copies among all wrong dependent two-hop DF responses:

| Model | Target-row h copies / wrong DF dependent answers | Share | All two-hop DF items |
| --- | --- | --- | --- |
| llada | 110/260 | 42.31% | 400 |
| dream | 64/147 | 43.54% | 800 |

For LLaDA's CF position sensitivity, excluding direction-b × layout-ab leaves
300 traces, 600 field observations and 100 source clusters:

| Estimator (normalized rank) | All cells | Excluding direction-b × layout-ab |
| --- | --- | --- |
| Raw source-averaged right − left | +0.290 [+0.235, +0.345] | +0.340 [+0.300, +0.380] |
| Adjusted for role and field identity | +0.290 [+0.235, +0.345] | +0.050 [+0.010, +0.100] |

Removing the cell unbalances role and field identity across positions. The raw
retained contrast is not an adjusted position coefficient. The adjusted +0.050
result is a secondary sensitivity analysis, not a replacement preregistered verdict.
These intervals use the original 10,000-resample source bootstrap, seed 7331.

## 7. Claims, limitations and scope

The report supports a dependency-sensitive forced-order effect in the controlled
design and substantial, model-dependent order effects on original single-turn
BFCL responses. It also establishes that a predicted prefix intervention has mixed
held-out performance and that representation/scoring must be reported explicitly.

The following bounds are material:

- Controlled tasks use one API family, supplied syntax and fixed value formats.
  Dependency role is linked to argument identity/type, and prompt length/content
  differs across hops. They do not isolate a general role-versus-position law.
- Native evaluation has 200 original questions in a fixed category mixture and two
  diffusion models. Conservative source grouping is not a guarantee against every
  paraphrase or pretraining overlap. It is not the full BFCL leaderboard.
- Native accuracy combines function choice, serialization, call count and arguments.
  NPF includes boundary-token argument spill. Rank/error and error-type associations
  are descriptive rather than independent causal interventions.
- All diffusion native arms use the same 384-pass budget and post-generation EOS
  cropping. A separate stopping/budget intervention would be needed to establish
  its role in observed gains. No test-based output repair or length retuning occurred.
- The narrow label audit detects 1 original held-out question
  with empty accepted-value sets for required arguments. It stays in every official
  denominator; the audit does not establish that all other annotations are perfect.
- Bootstrap intervals are approximate, including at ceiling. Non-rejection does
  not establish equivalence. The native six-comparison exact-test correction differs
  from the controlled two-comparison interval correction.
- None of these native single-turn results measures an interactive dependent tool
  chain with execution feedback. Stateful multi-turn claims require another study.

For the course report, the completed evidence can support the bounded conclusions
above. Counterfactual distractor and stopping-budget studies are possible follow-up
work; they should use a new frozen design and untouched data if added after inspection.

## 8. Reproducibility and figure use

Pinned model revisions used in the fresh native study are:

| Model | Pinned revision |
| --- | --- |
| llada | `08b83a6feb34df1a6011b80c3c00c7563e963b07` |
| dream | `05334cb9faaf763692dcf9d8737c642be2b2a6ae` |
| qwen | `a09a35458c702b33eeacc393d103063234e8bc28` |

Base source checkout: `fee38d30cef8b3380afd3cfd826ed60450bb2dfa` (dirty). A commit alone does not identify the
uncommitted experiment code. Scientific code, inputs, settings and model revisions
are bound by controlled freeze `0d354f4f96473319e0b88377f52f3ede0b20d355859d539eef8100761fec2e45` and native freeze `cbc1ebbfb0629769952f340732c259baa4c8d8f3c366936d64429aea19f0d161`.
The report generator's hashes and all inputs used here are in [diagnostics.json](diagnostics.json).
The native evaluator used BFCL 2026.3.23 and NumPy 1.26.4. The source reports retain
GPU/runtime metadata, paired statistics, complete-grid audits and original manifests.

Primary sources for checking the draft are the
[fresh controlled report](../bfcl_final/main_v1/report.md),
[controlled preregistration](../../experiments/bfcl/final_stage/main/PREREG.md),
[native held-out report](../bfcl_final/native_main_v1/report.md),
[native preregistration](../../experiments/bfcl/final_stage/native_main/PREREG.md),
[Exp 4 report](../exp4/report.md), [RQ1 report](../rq1/report.md),
[Stage 3 report](../stage3/report.md), and
[three-field study](../rq1_3f/report.md). The
[Exp 4 decisions](../../experiments/exp4/DECISIONS.md),
[Stage 3 decisions](../../experiments/stage3/DECISIONS.md) and
[three-field decisions](../../experiments/rq1_3f/DECISIONS.md) record earlier deviations.

The controlled run recovered two Dream workers after CUDA failures, retaining every
previously saved prediction. Native raw prediction checksums match the pre-scoring
completion audit. Rewriting this bundle preserves all experiment inputs, outputs,
primary analyses, scientific freezes and existing figure bytes.

Use [task_example.pdf](../figures/task_example.pdf) and
[pf_df_gap.pdf](../figures/pf_df_gap.pdf) for the **earlier synthetic** task and
value-length results. They do not depict native whole-response generation or the
new 32-row API-derived study. Existing `bfcl_errors` and `bfcl_commit_heatmap` figures
come from the archived BFCL run and should not be used for the fresh native results.
New native graphics should use the current CSV tables and retain the agreed compact
ACL layout/DejaVu Serif style. No figure is regenerated by this report command.

Rebuild the report, examples, CSV tables, diagnostics and validation from the repository root:

```bash
.venv/bin/python -m experiments.final_report
```

This loads completed analyses rather than rerunning primary bootstrap tests or
official scoring. It checks frozen source/data identities, raw hashes, score/cell
consistency, paired test identities, archive integrity and local report links, and
recomputes only the explicitly labeled secondary diagnostics.

See [README.md](README.md) for the bundle map and [validation.json](validation.json)
for checks. The previous report/diagnostics/font-validation bundle and its original
generator are preserved byte-for-byte under [archive/pre_fresh_bfcl](archive/pre_fresh_bfcl/README.md).
It is historical context and not an input to the current BFCL statistics.
