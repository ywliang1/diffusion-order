# Fresh BFCL final stage

**Current status:** the BFCL-derived controlled study is complete: pilot, difficulty
calibration, 400 held-out states, all 19,200 main decodes, official scoring and the
frozen paired analysis. See [the results and audit](../../../results/bfcl_final/main_v1/report.md)
and [the main preregistration](main/PREREG.md).

**Native BFCL development is also complete:** 50 original questions, all eight
workers, all 600 completions, and official scoring/trace checks. Python CF/L2R/NPF
accuracy is 68%/46%/74% for LLaDA and 52%/60%/70% for Dream; Qwen AR is 76%.
These are development results. See [the native report](../../../results/bfcl_final/native_v2/report.md).
The **native single-turn main study is complete and officially scored/analyzed**:
[native_main/README.md](native_main/README.md), [preregistration](native_main/PREREG.md).
It uses 200 reserved test questions and 2,400 completions across eight workers;
all 2,400 unique expected completions, official scoring and the frozen paired analysis
completed on 2026-12-01. Python CF/L2R/NPF accuracy is 77.5%/55%/74% for LLaDA and
37%/66%/65% for Dream; Qwen AR is 80.5%. See the
[held-out results](../../../results/bfcl_final/native_main_v1/report.md),
[current checkpoint](../../../results/bfcl_final/native_main_v1/status.md) and
[evaluation audit](../../../results/bfcl_final/native_main_v1/evaluation_audit.json).
Its stage numbers belong to the
external-validation roadmap, distinct from the completed controlled study.

**Completed native development (eight-worker execution v2):** [native_v2/README.md](native_v2/README.md).
It uses 50 original BFCL dev questions, whole-response CF/L2R and Python NPF, and a
fresh Qwen reference (600 completions). Another 200 native test IDs/source groups are
reserved for the separately frozen main study. The dev runner retains its original
test-generation guard; use `native_main` to execute the held-out study.
The protocol discloses a pinned nested-JSON parser issue and an original dev-label
defect; questions/answer keys are not rewritten. See [native inputs and status](../../../results/bfcl_final/native_v2/report.md).

Completed controlled-study stages:

- [Stage 1](STAGE1_PROTOCOL.md): eight simulator-backed development sources, with
  matched hops, real-simulator/official-checker validation and tokenizer checks.
- [Calibration](calibration/README.md): 16/32/64 rows; the fixed rule selected 32.
- [Main](main/README.md): 400 fresh held-out states, PF/DF/CF and matched controls;
  all runs and analysis complete. Recovery preserved every saved prediction.

The commands below document the original Stage 1 pilot and are retained for
reproduction. Starting the next native experiment requires a new manifest/protocol;
these commands do not launch that study.

Commands from the repository root:

```sh
B=/data/rbg/users/linrui/venvs/bfcl-eval-2026.3.23/bin/python
PYTHONNOUSERSITE=1 $B -m experiments.bfcl.final_stage.stage1 prepare
PYTHONNOUSERSITE=1 $B -m experiments.bfcl.final_stage.stage1 validate
.venv/bin/python -m experiments.bfcl.final_stage.stage1 tokens
.venv/bin/python -m experiments.bfcl.final_stage.stage1_run freeze
# On an authenticated, free GPU host; select a single GPU type for the full pilot:
bash experiments/bfcl/final_stage/run_stage1_gpu.sh --gpu 0
```

The launcher runs LLaDA then Dream **sequentially on the same GPU**, in bf16,
for 192 decodes each. It checks the frozen sources, fixtures, local model revisions,
and CUDA/bf16 support before generation. It uses local weights and does not download
packages or regenerate data. No BFCL environment is needed for model generation;
the pinned BFCL interpreter above was used for simulator/scorer validation.

Use `--check` to run preflight only, `--model llada` or `--model dream` to select one
model, and `--expect-gpu A100` (for example) to require a GPU family. Device indices
respect `CUDA_VISIBLE_DEVICES`. Rerun the identical command to resume; do not run
concurrent writers with the same trace/model identity. Keep both models on the same
GPU type. Defaults write `dev-gpu-*.jsonl` and `dev-gpu-*.state.json` under
`results/bfcl_final/stage1/traces/`; timestamped console logs go under `logs/`.
Each completed state must report `status: complete` and `completed_rows: 192`.
These are development outputs; the launcher does not run held-out experiments.

The freeze refuses source changes on resume. Record a protocol/version amendment before
changing fixtures, code or settings after outputs exist. These commands never load old
predictions or scores.

The **native BFCL external-validation roadmap** follows
[the full survey](../../../docs/bfcl_survey_and_final_stage.md) in this order:

1. **Harness and protocol (complete):** build source-grouped dev/test manifests from unused IDs;
   official Python/JSON prompts; fresh CF/L2R and Python name-prefix-first implementations;
   scorer validation; common output budget; runtime/power estimates. Freeze new
   `PREREG.md`, `DECISIONS.md`, code/config/model/data hashes before held-out generation.
2. **Main (complete, scored and analyzed):** 200 held-out single-call questions, both diffusion models, Python
   and JSON CF/L2R, Python name-prefix-first, and a newly generated AR reference.
   Fixed core size: 2,400 generations. Random-order arms and extra seeds are not included.
3. **Mechanism:** frozen format/EOS/length/schema controls with paired comparisons.
   Later protocol changes require a separate untouched split.
4. **Sequential extension:** optional for a narrow single-turn paper, required before
   claiming support on dependent tool chains. Use official multi-turn stateful evaluation.
5. **Audit/report:** validate completeness and compute every final metric from fresh outputs.

## Planned interfaces

The `native_main` held-out runner/scorer/analysis and protocol are now implemented
and frozen. The implemented
`stage1`, `calibration` and `main` modules above serve the completed controlled study:

| Planned component | Required behavior |
|---|---|
| `prepare.py` | Pin data; group related questions; reserve dev/test once; persist hashes/IDs. |
| `exp.py` / `ar.py` | Load only the new manifest; save fresh results; bind resume identity to config hashes. |
| `score.py` | Official, format-appropriate scoring; fail separately on checker exceptions; no inherited post-hoc repairs. |
| `analyze.py` | Require all expected arms; paired source-clustered analysis; new-study results only. |
| `configs/` | Versioned dev/main configurations after budget and policy validation. |

Use `results/bfcl_final/` for new manifests, traces, scores, logs, and reports. Do not copy
old outputs to initialize it. The old package's score levels and statistical conclusions
are neither baselines nor priors for this study.

`exposure.json` records the three prompts inspected while auditing available categories.
It supplements the automatically excluded historical prepared IDs. If additional prompts
or outputs are used in development, add their IDs/families before freezing the test split.
