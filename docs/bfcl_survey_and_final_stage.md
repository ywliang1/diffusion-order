# BFCL survey and plan for a fresh final-stage study

**Prepared:** 2026-11-28; finalized 2026-11-29; status updated 2026-11-30.
**Status:** the BFCL-derived controlled pilot, calibration, 400-state main study and
scoring/statistical audit are complete. Native BFCL **development** is also complete:
all eight workers, all 600 completions on 50 original questions, scoring and trace
checks. The separate **native main protocol is now frozen and ready to run** on the
200 reserved questions: [command and runner](../experiments/bfcl/final_stage/native_main/README.md),
[preregistration](../experiments/bfcl/final_stage/native_main/PREREG.md).
No native main predictions were generated during preparation.

**Fresh-start policy:** every score used in the final BFCL study must come from a new run under the new frozen protocol. Do not pool, reuse, or cite the previous experiment's predictions, scores, fitted analyses, or conclusions as evidence for this study. Old prepared item IDs are used only as exclusion metadata. Historical files remain archived for provenance.

**Priority update, 2026-11-29:** the subsequent discussion selected a BFCL-derived
matched dependency experiment as the closest extension of the synthetic tests. The
user approved new simulator states and matched controls after native-source diversity
proved limited. Stage 1 is governed by [STAGE1_PROTOCOL.md](../experiments/bfcl/final_stage/STAGE1_PROTOCOL.md);
its [report](../results/bfcl_final/stage1/report.md) documents that pilot. The subsequent
[calibration](../results/bfcl_final/calibration_v1/report.md) and
[400-state main study](../results/bfcl_final/main_v1/report.md) are now complete,
including all 19,200 main decodes and the frozen paired analysis. The broad single-turn
stages below remain an external-validation proposal; they are not the controlled
study's protocol or a frozen native BFCL experiment.

**Next action:** run the frozen native single-turn main study (Stage 2) on eight
GPUs, then score/analyze the complete grid. It contains 2,400 fresh completions,
including a new AR reference, and retains the 384-token full-response budget.
Its six primary Python contrasts, paired analysis, multiplicity and both JSON
scoring pipelines are fixed. Length/EOS interventions belong to a later separately
frozen robustness stage; no such intervention is silently added to the main study.
Sequential tool-use evaluation
(Stage 4) is optional unless the paper claims generalization to dependent tool chains.
The completed controlled study does not substitute for this native evaluation.

**Implementation update:** [native development](../experiments/bfcl/final_stage/native_v2/README.md)
is complete: 50 original questions, CF/L2R/Python NPF plus a fresh AR reference,
and all 600 dev completions. Python CF/L2R/NPF accuracy was 68%/46%/74% for LLaDA
and 52%/60%/70% for Dream; Qwen AR was 76%. These are descriptive dev results.
NPF is promising, while repeated extra calls explain much of LLaDA L2R's deficit;
no held-out or dependent-tool-chain conclusion follows yet. Its protocol records
a pinned JSON-parser bug and a native dev answer-key defect discovered in validation;
no original question or answer key is rewritten. [Current status and native examples](../results/bfcl_final/native_v2/report.md).

## 1. What BFCL provides, and what is installed here

BFCL is a collection of tool-calling evaluations, not one homogeneous test. Its official materials distinguish single-turn function calling, multi-turn/multi-step interaction, and agentic evaluation. The local package is **`bfcl-eval==2026.3.23`**, with files named **`BFCL_v4_*`**. Keep this snapshot fixed for the new study; upgrading is a separate design decision. [Official repository](https://github.com/ShishirPatil/gorilla/tree/main/berkeley-function-call-leaderboard), [category documentation](https://github.com/ShishirPatil/gorilla/blob/main/berkeley-function-call-leaderboard/TEST_CATEGORIES.md).

Local data directory:

```text
/data/rbg/users/linrui/venvs/bfcl-eval-2026.3.23/lib/python3.12/site-packages/bfcl_eval/data
```

The following counts come from the installed files and the generated [inventory](bfcl_inventory.json), not from a changing leaderboard. “Available” means not reserved by this project's exposure ledger; it says nothing about model pretraining contamination. Availability is ID-level: related variants must additionally be grouped when splitting.

### Single-turn categories

| Category | Local questions | Available before new dev/test split | What it tests | Priority |
|---|---:|---:|---|---|
| `simple_python` | 400 | 175 | One supplied function, one call; argument filling | Core |
| `multiple` | 200 | 0 | Choose one function from several candidates; one call | No fresh held-out IDs remain; omit from the fresh test |
| `parallel` | 200 | 200 | Several independent calls to one function | Secondary breadth |
| `parallel_multiple` | 200 | 200 | Several calls chosen from several functions | Secondary breadth |
| `live_simple` | 258 | 158 | Community-contributed one-function requests | Core |
| `live_multiple` | 1,053 | 1,028 | Community-contributed function selection | Core |
| `live_parallel` | 16 | 16 | Community-contributed parallel calls | Small descriptive supplement |
| `live_parallel_multiple` | 24 | 24 | Community-contributed multi-function parallel calls | Small descriptive supplement |
| `irrelevance` | 240 | 240 | Abstain when available tools cannot satisfy the request | Optional robustness |
| `live_irrelevance` | 884 | 884 | Community-contributed abstention cases | Optional robustness |
| `live_relevance` | 16 | 16 | Calls are appropriate despite competing abstention behavior | Too small for a primary effect estimate |
| `simple_java` | 100 | 100 | Function calls with Java-specific types/conventions | Defer |
| `simple_javascript` | 50 | 50 | JavaScript-specific types/conventions | Defer |

**Naming matters:** `multiple` is not a dependent chain of calls. Likewise, `parallel` calls are independent. Neither category by itself tests whether an earlier tool result must be obtained before a later call can be constructed. Those categories can test decoding-order effects within serialized calls, not the synthetic task's prerequisite/dependent intervention.

### Sequential, agentic, and format categories

| File/category | Local physical records | Available | Extra requirements / interpretation |
|---|---:|---:|---|
| `multi_turn_base` | 200 | 199 | Stateful simulator, execution feedback, multi-step/multi-turn loop |
| `multi_turn_miss_func` | 200 | 200 | Missing-function handling; shares underlying case families with other variants |
| `multi_turn_miss_param` | 200 | 200 | Missing-parameter clarification; case-family splitting required |
| `multi_turn_long_context` | 200 | 200 | Context-length support plus the sequential harness |
| `web_search` | 100 | 99 | Expanded into base/no-snippet conditions; search backend and tool loop required |
| `memory` | 155 | 154 | Expanded into three backends: KV, vector, recursive summary |
| `format_sensitivity` | 200 selected IDs | 153 | An ID selection manifest reusing the single-turn questions, not 200 independent new questions |

The installed package expands web-search and memory conditions; do not equate physical file rows with the number of scored configurations. Similarly, the official format study applies 26 prompt configurations to its selected questions. For this project, a smaller Python/JSON comparison would be a **BFCL-based controlled experiment**, not the complete official format-sensitivity benchmark. [Official format study](https://gorilla.cs.berkeley.edu/blogs/17_bfcl_v4_prompt_variation.html).

Official multi-turn evaluation checks system state and execution behavior, rather than merely matching a final call string. It therefore needs an agent loop and official simulators; applying our old single-turn AST script to these files would not constitute a valid multi-turn evaluation. [Official multi-turn methodology](https://gorilla.cs.berkeley.edu/blogs/13_bfcl_v3_multi_turn.html).

**Snapshot discrepancy:** some official web tables list 882 live-irrelevance and 18 live-relevance items. This installed snapshot contains **884 and 16**, respectively. The machine-readable inventory and frozen file hashes govern our experiments. Do not silently change the package to make counts agree with a web table.

### Exclusions and independence

- Previously prepared material contains **550 distinct IDs**: 400 historical test questions, 50 dev questions, and 100 sanity questions. Original/reversed schemas are the same underlying question, not independent samples. No old output or score is needed to build this exclusion set.
- Three prompts inspected during this survey are additionally reserved for development: `multi_turn_base_0`, `web_search_0`, and `memory_0-customer-0`. See [exposure.json](../experiments/bfcl/final_stage/exposure.json). Reserve the base-0 family across multi-turn variants as well.
- This leaves 175 + 158 + 1,028 = **1,361 eligible core single-turn IDs** before allocating the new dev set.
- The official format-selection manifest overlaps 47 historical prepared IDs. Its 200 IDs cannot simply be relabeled an untouched test set.
- When using live data, audit shared request/source IDs and near-duplicate questions before splitting. Keep related entries together and cluster inference at the resulting source group where needed. For multi-turn variants, group by the underlying base case, not the variant's complete ID.
- If a category has no unexposed questions, either omit it from the confirmatory test or explicitly call a newly generated evaluation on those same questions a replication. Do not describe it as a fresh held-out result.

## 2. What conclusions should the new experiments be able to support?

The conclusions are questions to test, not outcomes to manufacture. A null or negative result is valid.

| Proposed question | Evidence required | What would still be unsupported |
|---|---|---|
| Does commitment order affect realistic tool-call accuracy? | New paired generations on identical held-out BFCL questions under CF and L2R; official AST scores and item/source-clustered confidence intervals | A full BFCL leaderboard claim from our subset |
| Does an order advantage survive changes in output representation? | Same questions and function docs, independently prompted Python versus JSON output; strict scoring plus separately specified format diagnostics | Calling every strict-score difference a reasoning improvement |
| Does committing the function prefix first help CF? | A new, gold-free name-prefix-first policy compared with CF and L2R on the same Python items and forward-pass budget | Assuming schema order reveals a semantic dependency; using gold function names or gold span boundaries in a deployable method |
| Does the policy help in actual sequential tool use? | A fresh multi-turn run with execution feedback, official state/trajectory metrics, and a fixed interaction budget | Inferring this from `multiple`, parallel calls, or function-name rank correlations |
| Does the synthetic prerequisite/dependent effect transfer causally? | Explicit dependency annotation and a meaningful counterfactual intervention with suitable controls | Treating name-prefix-first or multi-turn success alone as a causal replication of the synthetic two-field experiment |

**Recommended paper scope:** first establish a fresh, well-controlled single-turn study of order, format, and function-prefix commitment. Add sequential evaluation if the paper will make claims about dependent *tool chains*. Without that stage, narrow the conclusions accordingly.

## 3. Stage-by-stage execution plan

### Stage 0 — Inventory, quarantine, and workspace reset

**Completed in the initial preparation:** inventory the pinned BFCL snapshot; reserve previously used IDs; archive historical scripts/configs/protocols with hashes; create a separate workspace for the new study. Old experiment outcomes are not part of the new evidence base. The controlled model runs were subsequently completed under their separate protocol. Native development is now complete; native held-out runs remain pending.

Deliverables: this survey, [bfcl_inventory.json](bfcl_inventory.json), [archive manifest](../experiments/bfcl/archive/stage4/MANIFEST.json), and [fresh-stage workspace](../experiments/bfcl/final_stage/README.md).

### Stage 1 — Build a fresh harness, develop the policy, and freeze the study

1. Pin the data files, scorer/package version, model snapshots, prompt builder options, code commit, and GPU type. Reasonable locally available candidates are LLaDA-8B-Instruct, Dream-v0-Instruct-7B, and a newly run Qwen2.5-7B-Instruct reference. Do not import old model scores or run-level analyses.
2. Choose new splits before generation. A proposed allocation is **50 dev** questions (10 unused `simple_python`, 10 `live_simple`, 30 `live_multiple`) and **200 held-out test** questions (50/50/100). After grouping related live entries, recheck feasibility and counts. Save exact IDs, category weights, exclusion reasons, seeds, and checksums. The category mixture is our study design, not an official aggregate.
3. Build Python and JSON prompts from BFCL's official formatter. Hold the user request and JSON function documentation constant when varying return format. The official JSON output uses a function/parameters structure; it is not interchangeable with the synthetic task's `a,b` scaffold.
4. Implement fresh CF and L2R runners. Prototype **name-prefix-first** for the single-call Python arm: generate the prefix left to right until a valid call-opening parenthesis is committed, then apply CF to the remaining canvas. Use the model's predicted name, not the gold name. Freeze what happens on malformed prefixes, prose, empty outputs, or failure to identify a call; retain all failures in scoring. Do not silently extend this rule to JSON or multi-call items without a separately validated definition.
5. Calibrate one common output budget from **new dev** token-length coverage across both tokenizers/formats, including an end token. Keep batch size 1, one token committed per pass, and the same vocabulary restrictions across compared diffusion policies. Check context limits, EOS cropping, tokens/pass, and measured runtime. A fixed 64-token canvas is not assumed adequate.
6. Validate official-scoring adapters on new known-answer fixtures, invalid calls, missing/unexpected arguments, empty lists, optional values, and both return formats. Treat scorer exceptions as harness failures, not model argument errors. A convenient rendered gold call is not the entire set of acceptable answers; validate against the checker’s full ground truth.
7. Develop and inspect outputs on dev only. Estimate power/CI precision from dev discordance and use that to select the test sample size. Two hundred items may resolve large order effects but cannot guarantee evidence of equivalence for small gaps.
8. Write and commit the new `final_stage/PREREG.md`, `DECISIONS.md`, manifests, and runnable configs **before the first held-out test decode**. Specify primary contrasts, practical-effect margins if used, multiplicity treatment, missing-run rules, and optional arms. This survey is a proposal, not that preregistration.

Exit condition: deterministic resume/merge behavior, validated scorer and span handling, feasible measured compute, fixed splits and policy, and a frozen protocol. Native development under `final_stage/native_v2/` is complete, including outputs, scoring and runtime measurements. The separate `final_stage/native_main/` protocol/runner/analysis are now frozen and ready. The completed controlled-study runner remains a distinct masked-argument task.

### Stage 2 — Fresh single-turn main study

**Implemented and frozen, 2026-11-30:** [native main protocol](../experiments/bfcl/final_stage/native_main/PREREG.md).
Use exactly the 200 previously reserved sources, 384 full diffusion passes per
completion, and 2,400 completions across eight workers (3 LLaDA, 4 Dream, 1 Qwen).
Six Python primary contrasts have category-stratified paired source bootstrap CIs
and Bonferroni-adjusted exact paired tests. JSON/format comparisons are secondary,
with both JSON pipelines reported. All runs must finish before scoring; no output
repairs or test-based tuning are permitted. The broader options below preserve the
original roadmap; the frozen protocol defines the actual main grid.

Run every condition from scratch on the same held-out questions:

| Arm | Model/condition settings | Proposed generations |
|---|---|---:|
| Core order × format | 200 items × 2 diffusion models × 2 return formats × {CF, L2R} | 1,600 |
| Function-prefix policy | 200 items × 2 diffusion models × Python name-prefix-first | 400 |
| Fresh AR reference | 200 items × 2 return formats × 1 AR model | 400 |
| Optional random diagnostic | 200 items × 2 diffusion models × 2 formats × 3 random seeds | +2,400 |

Thus the proposed core is **2,400 entirely new generations**, including 2,000 diffusion decodes and 400 AR generations. Random adds another 2,400. For common canvas length `L`, the core diffusion cost is `2,000 × L` full forward passes, before dev and any ablations. Measure GPU-hours in Stage 1; AR decoding has a different compute profile and is not an equal-compute algorithm comparison.

Primary outputs: strict official AST accuracy, parse validity, wrong-function/call-count/argument errors over **all** items, per-category results, paired policy differences, and 95% source-clustered intervals. Score the actual generated text with the official parser's documented normalization. If additional lenient parsing is used, define new rules prospectively from the new dev set and keep its results secondary; do not inherit the historical repair rules as established truth.

For the Python name-prefix arm, compare both against CF and against L2R: beating CF alone does not establish a benefit over the simple fixed order. Report every included question and every failed decode, rather than selecting parseable/correct outputs for the primary accuracy comparison. Reuse neither old scores nor old AR outputs.

### Stage 3 — Frozen mechanism and robustness checks

Use only predeclared secondary arms, or allocate a separate untouched split if the design changes after main outputs are inspected.

- Compare order effects across Python/JSON using paired differences, separating parse failure from errors in the function and arguments. Accuracy among parseable outputs is descriptive because parsing itself depends on the policy.
- Audit early end-token commitment, effective content length, and truncation. A predeclared larger-canvas arm can test sensitivity, but has higher compute and must be labeled accordingly.
- If schema reversal is included, change only parameter presentation order and preserve requiredness/semantics; do not equate that intervention with changing a dependency graph.
- Validate function-name token/character alignment against actual joint decoding before analyzing commit ranks. Rank/error associations are secondary and noncausal, especially when errors are rare.
- If adding parallel categories, allow sufficient canvas length for every call and use the official checker’s call matching, rather than requiring an arbitrary textual call order. Report the tiny live-parallel groups separately.

Exit condition: a defensible explanation of the observed effect, or a clearly stated unresolved mechanism. Do not introduce a new repair, length, or subset because it improves test accuracy.

### Stage 4 — Sequential tool-use extension, if needed for the paper’s claim

Start with `multi_turn_base`, not long-context, web search, or memory. A proposed scope is 20 development and 100 held-out **case families**, excluding the inspected base-0 family. Implement the official stateful tool dispatcher and conversation loop, handle feedback and clarification, and freeze per-response and per-episode budgets. Use the benchmark's controlled simulators, not arbitrary execution of generated code.

Newly generate all policies on the same episodes. Report official state/trajectory success, success by turn, tool-use errors, timeout/budget failures, calls/tokens/forward passes, and episode-level uncertainty. Multi-turn decoding policies operate within each assistant response; this alone does not isolate causal ordering between prerequisite and dependent calls.

Missing-function/parameter variants are later controls if resources permit. Web search and memory require additional backends and are not a prerequisite for this course project’s narrower order study. If this stage is omitted, do not claim generalization to sequential dependent tool chains.

### Stage 5 — Independent scoring audit and final report

Check expected versus observed counts, duplicate IDs, split/family overlap, scorer exceptions, and agreement between saved outputs and scores. Recompute tables/figures solely from the **new** results directory. Use the new code/data/model hashes in the report. Report positive, null, and adverse findings; claim equivalence only if the predeclared interval criterion is actually met.

## 4. Requirements for the new implementation

The archived harness is historical source, not the new active runner. Its limitations define implementation work, not findings about the benchmark:

| Requirement | Why it matters for the fresh study |
|---|---|
| Explicit dataset manifest and input path | The archived code hardcodes `results/bfcl`; new runs need independent data and output namespaces. |
| Run identity binds full configuration | Model, format, order, length, prompt/scorer/data hashes must be bound to resume state so stale runs cannot be reused. |
| Missing/partial scores fail validation | A report must not quietly omit a missing model/arm. |
| Scorer exceptions separated from model errors | Software failures must not inflate the argument-error rate. |
| Language/return-format-specific adapters | Java/JS, irrelevance, parallel, and multi-turn are not all interchangeable Python AST tasks. |
| Validated span localization | The sum of individually decoded token strings may not align with the jointly decoded output. |
| Correct budgets and metadata | Record GPU type, model revision, code state, length, seeds, timing, and forward passes on every new trace. |

New code/configs belong in `experiments/bfcl/final_stage/`; new data, traces, scores and reports belong in `results/bfcl_final/` or a new versioned stage, never `results/bfcl/`. The old `experiments.bfcl.exp/prep/score/ar/analyze` entry points have been retired into the archive. The root `lenient.py` exists only to preserve historical parser-test imports and is not the new scorer.

## 5. Reproduce this inventory

From the repository root, this reads installed benchmark files and historical **prepared IDs**, not old predictions or scores:

```sh
PYTHONNOUSERSITE=1 /data/rbg/users/linrui/venvs/bfcl-eval-2026.3.23/bin/python \
  -m experiments.bfcl.inventory --output docs/bfcl_inventory.json
```

The JSON contains exact eligible IDs, file/answer hashes, exposure definitions, and package version. It is an inventory, not the frozen dev/test manifest. If using another Python, pass the installed `--data-dir`; that interpreter must not be mistaken for the pinned evaluation environment.

The official source pages were consulted on 2026-11-28 to check benchmark semantics. Local versioned data and future frozen manifests take precedence for exact counts and experiment configuration.
