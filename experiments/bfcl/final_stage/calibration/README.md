# Larger-table development calibration

This is the next development run after the completed 4-/8-row pilot. It uses new
simulator states at **16, 32 and 64 rows**, eight sources per size, with matched hops,
both input/output layouts, and PF/DF/CF. Each model generates **576 decodes**;
both models total **1152**. See [PROTOCOL.md](PROTOCOL.md) for the changes, scope and
predefined difficulty rule. These are BFCL-derived controlled tasks, not native BFCL scores.

Fixtures, simulator/scorer validation, tokenizer audits and the freeze are prepared
in `results/bfcl_final/calibration_v1/`. Do not rerun preparation to launch generation.

From the shared checkout on a GPU host:

```bash
cd /data/rbg/users/linrui/llada
bash experiments/bfcl/final_stage/calibration/run_gpu.sh --gpu 0
```

This runs LLaDA then Dream sequentially on one GPU. To use two GPUs, launch one
model per terminal, preferably on the same GPU type:

```bash
bash experiments/bfcl/final_stage/calibration/run_gpu.sh --gpu 0 --model llada
```

```bash
bash experiments/bfcl/final_stage/calibration/run_gpu.sh --gpu 1 --model dream
```

Use `--check` for preflight only, or `--expect-gpu A6000` to check a GPU family.
`CUDA_VISIBLE_DEVICES` is honored. Use the same checkout, environment and pinned
local weights as the completed pilot. The launcher uses bf16, never downloads or
modifies fixtures, and refuses frozen-code/data mismatches. It does not run held-out data.

Traces and `.state.json` files go under `results/bfcl_final/calibration_v1/traces/`;
timestamped console logs go under `logs/`. The launcher verifies **576/576** unique
completed decodes for each selected model. Rerun the identical command to resume,
with only one writer per trace/model. Resume settings, including GPU index, must match.

After **both** models complete, summarize and verify official scoring on the coordinator:

```bash
PYTHONNOUSERSITE=1 /data/rbg/users/linrui/venvs/bfcl-eval-2026.3.23/bin/python \
  -m experiments.bfcl.final_stage.calibration.analyze
```

This requires the full grid and produces `results/bfcl_final/calibration_v1/dev-gpu-summary.json`.
It reports errors, per-size/hop/schedule accuracy and diagnostic difficulty candidates.
It does not automatically freeze the main study. Larger contexts cost more than the
first pilot; GPU runtime and memory requirements have not yet been measured for this grid.

Preparation commands, for provenance (already run; not needed on the GPU host):

```bash
PYTHONNOUSERSITE=1 HF_HUB_OFFLINE=1 .venv/bin/python -m experiments.bfcl.final_stage.calibration.prepare pool
PYTHONNOUSERSITE=1 /data/rbg/users/linrui/venvs/bfcl-eval-2026.3.23/bin/python -m experiments.bfcl.final_stage.calibration.prepare prepare
PYTHONNOUSERSITE=1 /data/rbg/users/linrui/venvs/bfcl-eval-2026.3.23/bin/python -m experiments.bfcl.final_stage.calibration.prepare validate
PYTHONNOUSERSITE=1 HF_HUB_OFFLINE=1 .venv/bin/python -m experiments.bfcl.final_stage.calibration.prepare tokens
.venv/bin/python -m experiments.bfcl.final_stage.calibration.run freeze
```
