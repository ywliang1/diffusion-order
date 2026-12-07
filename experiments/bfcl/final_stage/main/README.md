# Full BFCL-derived controlled study

**Completed:** all 19,200 decodes, official scoring and the frozen paired analysis.
See [the results and recovery audit](../../../../results/bfcl_final/main_v1/report.md)
and [the generated statistical report](../../../../results/bfcl_final/main_v1/main-report.md).
The commands below document how this frozen study was run and can verify/resume it.

The held-out main study uses **400 new states at 32 rows**, matched one-/two-hop
conditions, both input/output orders and PF/DF/CF. This is **9600 decodes per model,
19,200 total**. The 32-row choice follows the rule fixed before calibration; see
[PREREG.md](PREREG.md) for outcomes, scope, sample-size rationale and paired inference.
These tasks are BFCL-derived, not native benchmark questions or leaderboard results.

Fixtures and validations are prepared under `results/bfcl_final/main_v1/`. The main
freeze binds code, launcher, configuration, preregistration, data and model revisions.
Do not rerun preparation or change the frozen code to launch/resume generation.

## Run on eight GPUs

From a GPU host with this shared checkout, the existing `.venv` and pinned weights:

```bash
cd /data/rbg/users/linrui/llada
bash experiments/bfcl/final_stage/main/run_gpu.sh --gpus 0,1,2,3,4,5,6,7
```

GPUs 0–3 run LLaDA shards 0–3; GPUs 4–7 run Dream shards 0–3. Each worker processes
100 sources / 2400 decodes in bf16, keeping all conditions of a source together.
All eight workers start concurrently. Prefer the same GPU type. The default assumes
eight visible GPUs **on one host**; indices respect `CUDA_VISIBLE_DEVICES`. A rough
estimate from the A6000 development timings is 1.5 hours for LLaDA workers and 2 hours
for Dream workers, plus loading/concurrency overhead. This is not a runtime guarantee.

To check all devices and frozen artifacts without loading weights, add `--check`.
Use `--expect-gpu A6000` to require a GPU-name substring. The launcher uses local
weights and does not download packages or regenerate data. It prints each worker's
log path and waits for all workers. Run inside a persistent terminal session.

Each worker writes its own trace, atomic completion state and lock under `traces/`:
`main-{llada,dream}-shard{00,01,02,03}of04.jsonl` and adjacent `.state.json` files.
Console logs are timestamped under `logs/`. Rerun the **identical command** to resume;
finished shards skip model loading, and partial shards skip validated completed runs.
Concurrent writers to the same model/shard are rejected. Keep worker settings and
GPU indices identical when resuming. No hypothesis test runs on incomplete data.

## GPUs across multiple hosts

Launch the same eight model/shard combinations individually, one per free GPU, with
the shared output directory. For example:

```bash
.venv/bin/python -u -m experiments.bfcl.final_stage.main.run run \
  --model llada --gpu 0 --shard-index 0 --trace main
```

Repeat for LLaDA shard indices 1, 2, 3 and Dream shard indices 0, 1, 2, 3, assigning
each to its actual local visible GPU. All workers use the same frozen fixtures.
Keep the exact command for each worker for resumption. The global analysis requires
all four shards of **both** models regardless of where they ran.

## Analyze after all eight workers finish

On the coordinator, using the already installed pinned BFCL environment:

```bash
PYTHONNOUSERSITE=1 /data/rbg/users/linrui/venvs/bfcl-eval-2026.3.23/bin/python \
  -m experiments.bfcl.final_stage.main.analyze
```

This verifies all 19,200 unique run IDs, provenance and official scores, then computes
paired source-cluster bootstrap intervals. It produces `main-summary.json` and
`main-report.md` under `results/bfcl_final/main_v1/`. It requires complete data;
scorer exceptions and disagreements stop analysis. The two primary model-specific
price interactions have both descriptive 95% and Bonferroni-adjusted 97.5% intervals.

Native BFCL generalization is a separate later experiment. Do not interpret an
inconclusive interaction as evidence of schedule equivalence.
