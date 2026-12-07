# Experiments and results: an illustrated walkthrough

Prepared November 18, 2026, from the reports and saved traces on branch `phase2`.

This project studies **whether the order in which a masked diffusion language model fills an answer affects correctness**, especially when one answer field depends on another. We evaluate pretrained **LLaDA-8B-Instruct** and **Dream-v0-Instruct-7B**. These are inference experiments; we did not train these models here.

The strongest finding is that **committing a prerequisite field before a dependent field improves accuracy on our synthetic lookup tasks**. The real function-calling benchmark shows that generation order matters there too, but confidence-first decoding does not consistently outperform left-to-right decoding.

## How to read the examples

- A **table** is text in the prompt. Its rows contain arbitrary labels; words such as `frequency` and `notes` have no intended semantic relationship.
- The **gold answer** is the answer determined by those tables, or an acceptable reference call in the function-calling benchmark.
- The **model output** is what a saved run actually produced.
- A **commit** fills one masked token position. Once committed, that token stays fixed.
- **Output layout** is where fields appear in the final text. **Commit order** is the sequence in which their values are filled. These can differ.

| Order | Meaning |
|---|---|
| A-first / B-first | Fill field `a` / `b` first. |
| PF: prerequisite-first | Fill whichever field is the prerequisite first. That can be `a` or `b`. |
| DF: dependent-first | Fill the dependent field first. |
| CF: confidence-first | At each step, fill the remaining position whose best token has the highest probability. |
| L2R / R2L | Fill positions from left to right / right to left. |
| Random | Fill positions in a seeded random order; reported averages use three seeds. |

In the synthetic tasks, the JSON punctuation and field names are supplied. Usually only the answer values are masked. Both fields start masked in the main order comparisons. In the later BFCL benchmark, the entire output starts masked, including syntax and the function name.

All model examples below come from existing traces, not new generations. Synthetic JSON outputs are reconstructed from the recorded field values in their recorded layout. Prompt examples omit model-specific chat-wrapper tokens. Where a large input is excerpted, that is stated explicitly. Examples illustrate behavior; the aggregate results establish how common it is. Accuracy gaps are **percentage points**, and brackets give 95% confidence intervals.

## Experiment map

| Stage | What ran | Saved generation count |
|---|---|---:|
| Phase 1, Exp 1 | Copy two supplied values under three orders | 60 per model |
| Phase 1, Exp 2 | Direct / Shared-path / Separate-path lookup; 4, 8, 16 rows | 5,400 per model |
| Phase 1, Exp 3 | Hold `a` masked, correct, predicted, or wrong; predict `b` | 4,800 per model |
| Stage 0 equivalence | Replay the pilot with the new decoder; replay Exp 2 on another GPU type | 10,260 + 5,400 per model, plus batching checks |
| Phase 1.5 and 1.5b | Prompt-format and difficulty development | 19,800 per model |
| RQ1 | Swap dependency roles and output layouts; CF only | 1,600 per model |
| Exp 4 | Harder role/layout/hop task under eight order settings | 6,400 LLaDA; 12,800 Dream, plus 1,600 dev per model |
| Stage 3 | Two- and three-token values; CF, PF, DF | 9,600 total, plus a 9,600-generation rerun |
| Three-field study | Add independent field `h`; all six output layouts | 12,000 main + 1,440 dev total |
| BFCL | Real function-call benchmark; original and reversed schemas | 9,600 diffusion generations + 100 sanity generations |
| Qwen reference | Qwen2.5-7B-Instruct on the same BFCL prompts | 800 benchmark + 100 sanity generations |

A generation is one completed decoding run. Many generations share the same underlying problem, so these are not counts of independent questions. Additional small smoke tests checked the experiment pipelines.

## 1. Phase 1, Exp 1: can the models copy two values?

**Purpose:** check that the masking and decoding setup works before asking about dependencies.

Actual LLaDA example, source 0:

```text
Return only the JSON object with fields a and b; no explanation. Copy the values.
Input: a=config; b=eyes
```

Starting answer:

```text
{"a":"<MASK>","b":"<MASK>"}
```

Gold answer and actual A-first output:

```json
{"a":"config","b":"eyes"}
```

The recorded commits were `a=config`, then `b=eyes`.

**Results:** LLaDA achieved 100% on both fields under all three orders. Dream achieved 95–100%, depending on field and order. Both passed the copy sanity threshold.

**Interpretation:** both models can fill the scaffold. This experiment contains no dependency and does not establish a reasoning benefit.

Source: [Phase 1 report](../results/phase1/report.md). Trace: `results/phase1/traces/llada-exp1.jsonl`, run `llada-e1-n0-s0-Copy-A-first`.

## 2. Phase 1, Exp 2: does answer order matter on lookup tasks?

We generated 200 underlying sources at each table size, per model. Each source has a target key and values `A`, `H`, `B`, plus filler values. Three conditions preserve the target answers while changing where `b` comes from:

| Condition | How to get `a` | How to get `b` | Does `b` use the value returned as `a`? |
|---|---|---|---|
| Direct | Read target row | Read target row | No |
| Shared-path | Read target row | Follow `A → B` mapping | Yes |
| Separate-path | Read target row | Follow `H → B` mapping | No; it uses an auxiliary value |

### An actual Direct input and its outputs

LLaDA, four rows, source 0. This is the complete task text before the chat wrapper:

```text
Read the tables and return only the JSON object. No explanation.
Anchor (key A H value):
k02 frequency detect notes
k01 focus cloth raz
k00 manifest bud oil
k03 gas mun questions
Mapping (left right):
book eco
about cannot
wart nice
cljs pak
Target key: k02
Return only the JSON object with fields a and b; no explanation.
```

Gold answer:

```json
{"a":"frequency","b":"notes"}
```

| Order | Actual final output | Result |
|---|---|---|
| A-first | `{"a":"frequency","b":"detect"}` | `b` wrong: copied `H` |
| B-first | `{"a":"frequency","b":"notes"}` | Both correct |
| CF | `{"a":"frequency","b":"detect"}` | `b` wrong: copied `H` |

This shows why the original prompt was problematic: the supposedly easy Direct task could fail because the model selected the wrong column.

### The matching Shared-path input

For that same source, the tables become:

```text
Anchor (key A H value):
k02 frequency detect elite
k03 gas mun pictured
k00 manifest bud fin
k01 focus cloth tic
Mapping (left right):
frequency notes
manifest oil
gas questions
focus raz
```

The surrounding instruction and target key remain the same. Now the correct path is `k02 → frequency → notes`. All three orders produce `{"a":"frequency","b":"notes"}` on this particular item.

For Separate-path, the mapping instead contains `detect notes`: the path is `k02 → detect → notes`. That keeps lookup depth while removing the link through output field `a`.

### Aggregate results

At **eight rows**, Shared-path `b` accuracy was:

| Model | A-first | B-first | A-first advantage |
|---|---:|---:|---:|
| LLaDA | 75.5% | 32.0% | +43.5 [36.0, 51.0] points |
| Dream | 78.0% | 43.5% | +34.5 [27.5, 41.5] points |

However, **both models failed the task-validity gate at every size**. Direct accuracy was too low, and some paired-comparison requirements also failed. A gate is a predefined check of whether the task is suitable for the intended interpretation.

**Interpretation:** order changed answers, but the pilot could not cleanly distinguish dependency benefits from table-format confusion. Later experiments investigated this.

Source: [Phase 1 report](../results/phase1/report.md). Example traces: `results/phase1/traces/llada-exp2.jsonl`, run IDs beginning `llada-e2-n4-s0-Direct-` and `llada-e2-n4-s0-Shared-path-`.

## 3. Phase 1, Exp 3: what happens if we prefill the first field?

**Purpose:** test whether making a value visible in `a` changes the prediction for `b`.

We reused the pilot sources and predicted **only `b`** in each branch:

| Branch | State of `a` while predicting `b` |
|---|---|
| Masked | Remains masked |
| Gold | Correct `a` supplied |
| Predicted | Model's initial prediction for `a` supplied |
| Wrong | Another row's `a` supplied |

Using the actual Shared-path example above, the correct link is `frequency → notes`, while another row has `focus → raz`.

| Branch | Starting answer | Actual predicted `b` |
|---|---|---|
| Masked | `{"a":"<MASK>","b":"<MASK>"}` | `notes` |
| Gold | `{"a":"frequency","b":"<MASK>"}` | `notes` |
| Predicted | `{"a":"frequency","b":"<MASK>"}` | `notes` |
| Wrong | `{"a":"focus","b":"<MASK>"}` | `raz` |

The Wrong branch follows the supplied wrong link. In the Masked branch, `a` stays masked: it is not a complete two-field generation.

**Aggregate results at eight rows:**

| Model | Correct prefill versus Masked: gain in Shared-path `b` accuracy | Wrong prefill: `b` equals wrong row's mapped value, Shared-path | Same wrong-value match, Separate-path |
|---|---:|---:|---:|
| LLaDA | +46.0 [39.0, 53.5] points | 93.5% | 6.5% |
| Dream | +36.0 points | 90.0% | 26.0% |

**Interpretation:** the visible prerequisite can steer the dependent prediction, including toward a wrong answer. This is a fixed-context intervention, not a comparison of complete generation methods with equal total compute. It also inherits the pilot's format limitations.

Source: [Phase 1 report](../results/phase1/report.md). Trace: `results/phase1/traces/llada-exp3.jsonl`, run IDs beginning `llada-e3-n4-s0-Shared-path-`. Held Wrong value is reconstructed from the saved word pool and source generator; the trace's `predicted_A` field records the initial prediction, not the held Wrong value.

## 4. Audit and Stage 0: do we trust the implementation?

These were engineering checks using the pilot inputs, rather than new linguistic tasks.

- The new shared `dlm/` decoder reproduced **10,260/10,260 pilot generations per model** on A6000 GPUs, including token commits and probabilities.
- Batching changed some decisions: only **149/150 LLaDA** and **139/150 Dream** decisions matched unbatched decoding. Later stages therefore used batch size 1.
- Replaying Exp 2 on A100 GPUs changed **2.4% of LLaDA** and **4.8% of Dream** row decisions. Maximum cell-level `b` accuracy changes were only 1.0 and 1.3 points, respectively.

For example, the Direct outputs in Section 2 are among those replayed exactly on A6000. Across GPU types, small numerical changes can alter close token or position choices. This matters when interpreting detailed commit sequences.

Source: [equivalence report](../results/equivalence/report.md) and [audit](../AUDIT.md).

## 5. Phase 1.5 / 1.5b: can clearer prompts fix the task?

**Purpose:** find a format where direct reading is reliable while dependent lookup remains moderately difficult. The intended band was roughly Direct ≥90% and Shared-path 40–80%, alongside other checks.

We tried explicit column labels, reordered columns, extra instructions, removing the chat wrapper, larger tables, and decoy mappings.

Actual LLaDA V2 example, four rows, source 0:

```text
Read the tables and return only the JSON object. No explanation.
Anchor:
key=k01 | a=award | h=zone | c=wat
key=k00 | a=beautiful | h=arrays | c=prime
key=k03 | a=python | h=lighting | c=conj
key=k02 | a=zer | h=adjust | c=esac
Mapping:
a=python | b=pea
a=zer | b=tracker
a=beautiful | b=maybe
a=award | b=compose
Target key: k01
Return only the JSON object with fields a and b; no explanation.
```

Gold answer and actual output under A-first, B-first, and CF:

```json
{"a":"award","b":"compose"}
```

**Results:** explicit formats often fixed the reading problem, but also made lookup too easy. LLaDA reached 100% on the initial V2/V3 Shared-path cells through 16 rows. With larger tables, LLaDA's Shared-path accuracy was still 88.3% at 128 rows in V2. Dream could reach the desired lookup difficulty, but its Direct accuracy then fell below the threshold. Decoys damaged the Separate-path control.

**No format passed the complete gate for either model. No Phase 1.5 test split was run.**

**Interpretation:** part of the original LLaDA order effect was plausibly format confusion. Later studies used V2 with their own chosen sizes; V2 should not be described as having passed the original validation gate.

Sources: [1.5 dev report](../results/phase1_5/dev_report.md), [1.5b dev report](../results/phase1_5b/dev_report.md). Example trace: `results/phase1_5/traces/dev-llada.jsonl`, run IDs beginning `llada-dev-V2-e2-n4-s0-Shared-path-`.

## 6. RQ1: does CF follow dependency role or output position?

**Purpose:** separate three things that the pilot mixed together: prerequisite/dependent role, left/right output position, and field identity (`a`/`b`).

We swapped which field was given by the anchor, swapped output layout `ab`/`ba`, and compared two-hop items with one-hop controls. Each source generated eight conditions. Only CF ran in this study.

Actual LLaDA source 0 has the following relevant input rows, excerpted from an eight-row anchor and eight-row mapping:

```text
Anchor:
key=k01 | a=als | h=little | c=hack
Mapping:
a=als | b=jan
Target key: k01
```

| Supplied output scaffold | Actual commit sequence | Actual final output |
|---|---|---|
| `{"a":"<MASK>","b":"<MASK>"}` | `b=jan`, then `a=als` | `{"a":"als","b":"jan"}` |
| `{"b":"<MASK>","a":"<MASK>"}` | `a=als`, then `b=jan` | `{"b":"jan","a":"als"}` |

Both are correct. This example also shows that the model can derive the dependent answer before explicitly writing its prerequisite.

**Aggregate results at eight rows:**

| Model | Prerequisite committed first, two-hop | Matched one-hop control | Output-position effect on normalized rank |
|---|---:|---:|---:|
| LLaDA | 78.4% | 51.1% | +0.013 [−0.018, +0.043] |
| Dream | 68.9% | 49.9% | −0.052 [−0.090, −0.015] |

Rank runs from 0 = earliest to 1 = latest. Here the position effect is right minus left: Dream's negative value means a small tendency to fill the right field earlier. LLaDA's position effect was negligible; dependency-role associations were much larger in both models.

**Interpretation:** CF often fills prerequisites first, but this is not proof of the model's internal reasoning sequence. Position effects vary by model and task difficulty.

Source: [RQ1 report](../results/rq1/report.md). Trace: `results/rq1/traces/main-llada.jsonl`, runs `llada-main-n8-s0-da-ab-h2-CF` and `llada-main-n8-s0-da-ba-h2-CF`.

## 7. Exp 4: does forcing prerequisites first improve accuracy?

**Purpose:** compare generation orders on harder problems, with role/layout swaps and one-hop controls. Both answer fields start masked; PF does not receive the gold prerequisite.

LLaDA used 128 rows and 100 sources. Dream used 16 rows and 200 sources. Eight order settings included three random seeds.

Actual LLaDA source 6, relevant input rows only. The full prompt contained 128 anchor rows and 128 mapping rows:

```text
Anchor:
key=k52 | a=assigned | h=blind | c=popup
Mapping:
a=assigned | b=cele
Target key: k52
Return only the JSON object with fields a and b; no explanation.
```

Gold answer:

```json
{"a":"assigned","b":"cele"}
```

| Order | Actual commits | Actual final output |
|---|---|---|
| PF | `a=assigned`, then `b=cele` | `{"a":"assigned","b":"cele"}` |
| DF | `b=blind`, then `a=assigned` | `{"a":"assigned","b":"blind"}` |
| CF | `a=assigned`, then `b=cele` | `{"a":"assigned","b":"cele"}` |

DF selected the target row's auxiliary `h` value for `b` and could not revise it after filling `a`.

**Main results: dependent-field accuracy on two-hop items**

| Model | PF | CF | DF | L2R | R2L | Random |
|---|---:|---:|---:|---:|---:|---:|
| LLaDA | 89.5% | 76.8% | 35.0% | 59.5% | 65.0% | 62.3% |
| Dream | 96.5% | 95.6% | 81.6% | 88.8% | 89.4% | 89.2% |

The stronger comparison asks whether the PF advantage is larger when there is a dependency:

| Model | PF − DF, two-hop | PF − DF, one-hop | Difference between these gaps |
|---|---:|---:|---:|
| LLaDA | +54.5 [49.7, 59.2] | −1.0 [−2.8, 0.5] | +55.5 [50.7, 60.2] |
| Dream | +14.9 [11.8, 18.1] | +8.6 [6.0, 11.2] | +6.2 [2.4, 10.2] |

**Interpretation:** this is the strongest evidence that prerequisite-first generation helps specifically on dependency-sensitive tasks. The effect survives beyond the flawed pilot format.

**Limits:** V2 had not passed the original format gate. Sizes were calibrated separately, so model effect sizes are not directly comparable. Dream's selected dev setting had 96% two-hop accuracy, outside the intended 40–80% band; its result is close to ceiling. Output-position effects were larger here, especially for LLaDA, but field identity and particular task configurations complicate their interpretation.

Sources: [Exp 4 report](../results/exp4/report.md), [decisions](../experiments/exp4/DECISIONS.md). Example trace: `results/exp4/traces/main-llada.jsonl`, run IDs beginning `llada-main-n128-s6-da-ab-h2-`.

## 8. Stage 3: does the result survive longer values?

**Purpose:** test values occupying two or three tokens rather than one. These are concatenated token-compatible labels, not necessarily natural words. LLaDA used 64 rows and Dream 16; orders were CF, PF, and DF.

Actual LLaDA two-token example, source 66, excerpted from 64-row tables:

```text
Anchor:
key=k01 | a=posingstamp | h=authack | c=executionlayer
Mapping:
a=posingstamp | b=comingurge
Target key: k01
```

Starting answer has two masked token positions per value:

```text
{"a":"<MASK><MASK>","b":"<MASK><MASK>"}
```

| Order | Actual final output | Result |
|---|---|---|
| PF | `{"a":"posingstamp","b":"comingurge"}` | Both correct |
| DF | `{"a":"posingstamp","b":"authack"}` | Dependent wrong |
| CF | `{"a":"posingstamp","b":"comingurge"}` | Both correct |

CF's actual commits were `a: stamp`, `a: posing`, `b: urge`, `b: coming`. It filled the second token of each field before the first, yet produced the correct final strings.

**Aggregate results:**

| Model | Tokens per value | PF − DF, two-hop | PF − DF, one-hop |
|---|---:|---:|---:|
| LLaDA | 2 | +42.8 [38.5, 46.8] | +0.2 |
| LLaDA | 3 | +42.0 [37.0, 47.0] | 0.0 |
| Dream | 2 | +3.2 [1.2, 5.8] | +0.2 |
| Dream | 3 | +14.5 [10.0, 19.2] | +1.5 |

The dependency-specific advantage was supported in all cells except Dream with two-token values, where evidence was partial: the interval for the difference between the two-hop and one-hop gaps touched zero. CF generally filled fields as blocks, without a consistent left-to-right order inside a field.

A complete rerun reproduced **all 9,600 commit sequences and their probabilities** on the same GPU type. It was an A100 determinism check, not a cross-hardware replication.

Sources: [Stage 3 report](../results/stage3/report.md), [rerun comparison](../results/stage3_rerun/compare.json). Example trace: `results/stage3/traces/main-k2-llada.jsonl`, run IDs beginning `llada-main-n64-s66-da-ab-h2-`.

## 9. Three-field study: does dependency role change the position effect?

**Purpose:** estimate whether moving a field to another output slot affects prerequisites and dependents differently.

With only two output fields, the particular rank interaction we had planned is mathematically unidentifiable: the two field ranks sum to a constant. Longer values do not fix that. We therefore added independent reference field `h` and tested all six output layouts.

Actual LLaDA eight-row example, source 0, relevant rows only:

```text
Anchor:
key=k03 | a=scanf | h=rib | c=unn
Mapping:
a=scanf | b=footnote
Target key: k03
Return only the JSON object with fields a, b and h; no explanation.
```

| Output layout | Actual commit order | Actual final output |
|---|---|---|
| `a,b,h` | `h`, then `b`, then `a` | `{"a":"scanf","b":"footnote","h":"rib"}` |
| `a,h,b` | `h`, then `a`, then `b` | `{"a":"scanf","h":"rib","b":"footnote"}` |

**Results:** the predefined interaction tests were inconclusive for LLaDA at both sizes and supported for Dream at eight rows. However, the one-hop controls also showed interactions, sometimes as large or larger, despite lacking the dependency. The prerequisite label also tracked where a value appeared in the input. One preregistered slot-effect measure additionally turned out to mix in the reference field's position effect; the report documents the correction.

**Interpretation:** we cannot attribute the observed interaction specifically to dependency structure. This is an unresolved design limitation, not clean evidence that dependencies change sensitivity to output position.

Sources: [three-field report](../results/rq1_3f/report.md), [decisions](../experiments/rq1_3f/DECISIONS.md). Example trace: `results/rq1_3f/traces/main-n8-llada.jsonl`, runs ending `s0-da-abh-h2-CF` and `s0-da-ahb-h2-CF`.

## 10. BFCL: what happens on real function-call outputs?

**Purpose:** see whether order matters outside the synthetic scaffold. We evaluated 400 benchmark items: 200 `simple_python` and 200 `multiple` items. Each model ran original and reversed schemas under L2R, R2L, CF, and three random seeds, with a 64-token output canvas.

The model produces a call as text. The benchmark checks the parsed function name and arguments with its official AST checker; we are not executing the requested functions to evaluate their numerical results. L2R here is the diffusion model filling positions left to right. Qwen, below, is a separate autoregressive model.

### Actual example: LLaDA's output-format problem

Item `simple_python_41` asks:

```text
Calculate the electromagnetic force between two charges of 5C and 7C placed 3 meters apart.
```

The supplied schema describes `electromagnetic_force(charge1, charge2, distance, medium_permittivity=8.854e-12)`; its first three arguments are required. This is a readable signature summary of the actual JSON schema. The system instruction asks for a list of function calls and no extra text.

Reference call:

```python
[electromagnetic_force(charge1=5, charge2=7, distance=3)]
```

Actual LLaDA L2R output:

```json
[
    "electromagnetic_force",
    {"charge1": 5, "charge2": 7, "distance": 3, "medium_permittivity": 8.854e-12}
]
```

Actual LLaDA CF output:

```python
[
    electromagnetic_force(charge1=5, charge2=7, distance=3)
]
```

Strict scoring rejects the L2R output's representation and accepts CF. A secondary lenient parser converts the L2R representation into a call and then scores it correct. This illustrates a format benefit that should not be presented as stronger dependency reasoning.

### Actual example: Dream's argument error

Item `simple_python_16` asks:

```text
Calculate the derivative of the function 2x^2 at x = 1.
```

The supplied schema describes `calculus.derivative(function, value, function_variable='x')`. An acceptable call is:

```python
[calculus.derivative(function="2*x**2", value=1, function_variable="x")]
```

Actual Dream L2R output is exactly that accepted call. Actual CF output is:

```python
[calculus.derivative({"function": "2*x**2", "value": 1})]
```

The official checker classifies CF as an argument error: it supplies a dictionary as one positional argument rather than the required arguments. Lenient parsing does not fix it. Dream's R2L output on this item is simply:

```text
The given question lacks the parameters required by the function.
```

### Aggregate results on original schemas

| Model and scoring | L2R | R2L | Random | CF |
|---|---:|---:|---:|---:|
| LLaDA, strict | 41.2% | 7.2% | 18.7% | 50.5% |
| LLaDA, lenient | 55.2% | 25.0% | 27.6% | 56.0% |
| Dream, strict | 77.5% | 6.2% | 15.0% | 66.0% |
| Dream, lenient | 79.8% | 12.2% | 18.2% | 67.8% |

- LLaDA's CF − L2R difference falls from **+9.2 [3.5, 15.0]** strict to **+0.8 [−5.5, 7.0]** lenient. Its strict advantage is largely about formatting.
- Dream's CF deficit persists: **−11.5 [−17.0, −6.0]** strict and **−12.0 [−17.5, −6.5]** lenient. Argument errors contribute to this deficit.
- R2L and random perform poorly in both models. Reversing schema order changes diffusion accuracy by at most 3.5 points in the reported contrasts.
- Lenient scoring is secondary; its rules were chosen after observing failure types and registered before applying that secondary scoring.

**Autoregressive reference:** Qwen2.5-7B-Instruct achieved **95.8% [93.8, 97.8]** on original schemas and 91.5% on reversed schemas. Different models and GPU types were used, so this is a descriptive reference, not a controlled causal comparison of diffusion versus autoregression.

**Interpretation:** generation order matters on realistic function-call text, but the benchmark does not establish a general CF advantage or directly test prerequisite/dependent field order.

Source: [BFCL report](../results/bfcl/report.md). Inputs: `results/bfcl/items.jsonl`. Outputs: `results/bfcl/traces/test-orig-{llada,dream}.jsonl`, identified by the item IDs and orders above. Strict and lenient decisions are saved under `results/bfcl/scores/`.

## What this gives us for the NLP final project

The evidence supports a project about **generation order in dependency-sensitive structured prediction**:

1. Controlled lookup tasks let us manipulate the relationship between answer fields.
2. Forcing a prerequisite to be committed first improves dependent-field accuracy, especially on LLaDA, and the benefit survives two- and three-token values.
3. CF often chooses prerequisites first, but input position, output layout, and close confidence ties complicate explanations of that behavior.
4. On real function-call outputs, order affects both syntax and arguments. CF is not consistently better than L2R.

The report should carry the limitations alongside those claims: the pilot's column confusion, the failed format-selection gate, Dream's near-ceiling setting, hardware sensitivity, and the three-field input-position confound. No Phase 1.5 held-out test results exist. A redesigned input-position control is a proposed next step, not a completed experiment.

## Further reading and existing figures

- [Team update](../results/TEAM_UPDATE.md): complete experiment history, caveats, and proposed next steps.
- [Technical summary](../results/SUMMARY.md): consolidated estimates and reproduction commands.
- [Accuracy-gap figure](../results/figures/pf_df_gap.png).
- [Rank by role and output position](../results/figures/rank_role_position.png).
- [BFCL error types](../results/figures/bfcl_errors.png).
- [BFCL commit patterns](../results/figures/bfcl_commit_heatmap.png).

The aggregate numbers above come from those reports. Example outputs and sequences were checked against the existing JSONL traces; synthetic source targets were also checked against deterministic reconstruction from the recorded seeds and saved value pools. This walkthrough did not rerun models or recompute the statistical analyses.
