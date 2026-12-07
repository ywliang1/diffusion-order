# Native BFCL held-out main study

**Checkpoint, 2026-12-01:** all eight workers, 2,400 completions, official scoring
and the frozen paired analysis are complete. Raw predictions and all scientific
freezes are unchanged. See [the held-out results](../../../../results/bfcl_final/native_main_v1/report.md)
and [current status](../../../../results/bfcl_final/native_main_v1/status.md).

This study uses the **200 original BFCL questions reserved before development**,
with the same prompts and whole-response decoding. The native development pilot
is complete; these are new held-out generations, separate from both that pilot and
the earlier BFCL-derived synthetic study.

Read [the frozen protocol](PREREG.md). The grid has **2,400 completions**:
LLaDA/Dream Python CF/L2R/NPF and JSON CF/L2R, plus a fresh Qwen AR reference in both
formats. All diffusion arms use 384 full forward passes. Python official correctness
has six prespecified paired comparisons, with source-stratified bootstrap intervals
and Bonferroni-adjusted exact paired tests. Both JSON scoring pipelines remain visible.

On the GPU host, from the repository root, run in a persistent terminal:

```bash
bash experiments/bfcl/final_stage/native_main/run_main.sh --gpus 0,1,2,3,4,5,6,7
```

There are eight independent workers: three LLaDA, four Dream, one Qwen. Roughly
10 hours on eight A6000s is a development-based estimate. Any smaller nonempty GPU
list works by queuing, for example `--gpus 2,3`; GPU indices can change on resume.
`--check` checks CUDA/bf16 and the frozen artifacts without loading model weights or
generating predictions. Repeating the command resumes saved work; no completed
prediction is rerun. Do not start concurrent launchers on the same devices.

Outputs, worker state and timestamped logs go under
`results/bfcl_final/native_main_v1/`. No historical predictions initialize this run.
All generated syntax and repeated calls remain in scoring; there is no supplied
gold function name or argument scaffold. Do not interpret any advantage as proof
of the synthetic prerequisite/dependent mechanism or dependent tool-chain ability.

When generation finishes, run the complete-grid CPU evaluator:

```bash
PYTHONNOUSERSITE=1 /data/rbg/users/linrui/venvs/bfcl-eval-2026.3.23/bin/python \
  -m experiments.bfcl.final_stage.native_main.evaluate
```

It refuses incomplete arms and verifies the pinned native dataset/scorer, then writes
`main_scores.jsonl`, `main_quality_notes.json`, `main_summary.json` and `report.md`.
It reads original native answers only after completeness checks. Do not tune settings
from partial held-out metrics. Source changes after the freeze require a versioned
amendment; leave completed development and controlled-study freezes intact.
