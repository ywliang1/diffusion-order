# Stage 1: BFCL-derived matched dependency pilot

Status: the first full GPU development grid completed: **192/192 decodes per model,
384 total**. Both models score 100% across both hops and all schedules at 4 and 8 rows.
The harness works, but this development difficulty has a ceiling effect. Difficulty
calibration is needed before freezing the held-out study. No held-out generation has run.

The user approved BFCL-derived simulator states with new values and matched controls.
These are adapted controlled tasks, not unmodified BFCL benchmark items or leaderboard scores.

## Native-source feasibility

The pinned BFCL snapshot has 200 base multi-turn cases, 50 with TradingBot initial state.
Resolving the simulator's documented defaults yields 48 state-eligible cases / 56 order
records for order ID → stock symbol → current price. They reduce to two relevant
order/quote lookup fingerprints and only two distinct symbol/current-price answers.
There are zero same-turn reference sequences containing all three functions for either
the company-name→symbol→quote→order or order-details→quote→order candidate chain.
These are structural findings for this candidate family, not a claim that every BFCL
dependency is unsuitable. Counts and source hashes: [native_feasibility.json](native_feasibility.json).

## New development design

- Eight fresh seeded simulator states, four each at 4 and 8 rows.
- Target call: `place_order(order_type="Buy", symbol=…, price=…, amount=1)`.
- Two-hop: order ID → symbol → current quote. Historical order prices are distractors.
- One-hop: materialized order/current-quote join gives both values; volume is filler.
- Same gold call in the matched pair; current-price answer occurs exactly once in either prompt.
- Input-table order and output-field order are counterbalanced. Both fields start masked.
- Real argument types: two symbol tokens and six numeric-price tokens, fixed in advance.
- 64 conditions × PF/DF/CF = 192 decodes/model; 384 for the full two-model development grid.

The actual BFCL simulator validates all eight lookup chains and gold order executions.
The official AST checker accepts all eight gold calls and rejects all eight wrong-price
controls. [Simulator validation](simulator_validation.json).

All 64 conditions align with the pinned real tokenizer of each model. Total context
ranges: LLaDA 307–479 tokens; Dream 302–467. Every run has eight masked content tokens.
[Tokenizer audit](token_audit.json), [fixture manifest](manifest.json).

See [the concrete matched input/scaffold/gold example](example.md).

The pilot freeze SHA256 is `bfce7bcc4ffd465699faa30d3407b34f7a36cbe57e24a61f080e1368c4203856`.
Base checkout: `fee38d30cef8b3380afd3cfd826ed60450bb2dfa` (dirty; the freeze records
exact runner, decoder and protocol hashes, including uncommitted files).

## Model-run status

The user launched both GPU runs on `rosetta21.csail.mit.edu`, using NVIDIA RTX A6000
GPUs in bf16. Each run contains all 64 frozen conditions × three schedules, without
duplicate run IDs or missing cells. Total times including loading were 441.7 seconds
for LLaDA and 437.7 seconds for Dream.

| Model | Task | PF | DF | CF |
|---|---|---:|---:|---:|
| LLaDA | Two-hop | 32/32 | 32/32 | 32/32 |
| LLaDA | One-hop control | 32/32 | 32/32 | 32/32 |
| Dream | Two-hop | 32/32 | 32/32 | 32/32 |
| Dream | One-hop control | 32/32 | 32/32 | 32/32 |

These are full-call accuracies. The observed PF − DF gap is zero for both tasks and
models. This ceiling result does not establish schedule equivalence at harder
difficulties or on native BFCL. There are eight independent development sources;
the input/output layouts are repeated conditions within a source.

Post-run checks confirm the exact frozen fixture/code hashes and model revisions,
all expected cells, bf16/CUDA metadata, eight distinct token commitments per decode,
and the specified PF/DF field order. The official BFCL AST checker independently
accepts all **384/384** calls and agrees with the runner. [GPU pilot summary](gpu_pilot_summary.json).

## Earlier CPU plumbing checks

The coordinator has no CUDA device, and its remote GPU authentication failed, so the
initial harness check used CPU float32. These checks are separate from the GPU results.

Both CPU float32 models loaded successfully. The initial 240-second budget was exceeded
during checkpoint loading (LLaDA 341 seconds, Dream 320 seconds), leaving zero completed
decodes. A new, separately named 900-second CPU smoke uses one source and one input/output
layout, for six decodes per model (both hops × PF/DF/CF). This extension was for loading
and pipeline checks, with no task, decoding, scoring, or fixture changes.

The extended smoke completed **6/6 decodes per model**: both hops × PF/DF/CF, on
one source (`dev-n4-s0`) with orders-first input and symbol-first output. LLaDA took
242 seconds and Dream 229 seconds including warm-cache loading, while sharing the
CPU host. This is a pipeline check, not a timing comparison or an independent six-item
sample. Both models produced the correct symbol, price, and complete call in all six
conditions. The observed call was:

```python
place_order(order_type="Buy", symbol="QUAS", price=287.62, amount=1)
```

These one-source CPU outputs provide no evidence for or against a schedule gap.
The official BFCL AST checker independently accepts all 12 generated calls and agrees
with the runner's full-call scores. All traces have eight distinct token commitments;
PF and DF obey their specified field order. [CPU smoke summary](cpu_smoke_summary.json).

The full test suite passes: **66 passed**. The GPU launcher's shell syntax, help, invalid
argument handling, and rejection of this CPU-only host have been checked. The actual
GPU path subsequently completed both model grids.
Five additional preflight branches were exercised with mocked CUDA, including selecting
the requested device and rejecting changed fixtures, a wrong GPU family, and lack of
native bf16. These are launcher checks, not GPU execution. [Launcher validation](launcher_validation.json).

## GPU command

On a free GPU host with this shared checkout and its existing environment/weights:

```bash
cd /data/rbg/users/linrui/llada
bash experiments/bfcl/final_stage/run_stage1_gpu.sh --gpu 0
```

The launcher runs LLaDA then Dream on the same visible GPU in bf16, verifies frozen
code/fixtures and model revisions, and generates **192 decodes per model**. It never
regenerates fixtures or refreezes the pilot. To preflight without generation, add
`--check`. To run one model, add `--model llada` or `--model dream`. Rerun the identical
command to resume; use only one writer per trace/model. Settings must remain identical.

Outputs: `results/bfcl_final/stage1/traces/dev-gpu-{llada,dream}.jsonl`, adjacent
`.state.json` completion files, and timestamped console logs under `logs/`.
The launcher checks for `status: complete` and `completed_rows: 192` for each model.
This is the development pilot, not the final held-out experiment.

## Limits and next gate

This is one API family and a scaffolded argument-completion task. It does not test
function selection or free-form syntax generation. Dependency role is linked to argument
identity and type (symbol versus numeric price), so the pilot is not an H1 role/position
study. Context lengths can differ between hops. Eight generated states are development
fixtures, not a powered held-out evaluation.

The first model pilot and harness validation are complete. The current 4-/8-row tasks
are too easy to study accuracy differences between schedules. Next, calibrate larger
tables on development states, examine evidence-location and field/type confounds, and
choose the source count before freezing a separate final protocol. Difficulty should
avoid floor/ceiling effects without selecting for a preferred schedule ordering.
Native BFCL evaluation remains an external-validation stage.
