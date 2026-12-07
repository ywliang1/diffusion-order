> **Execution update:** no native generations had started when the user requested
> eight workers. The active run is now [native_v2](../native_v2/report.md), with
> identical inputs/methods and revised sharding. This v1 record is preserved;
> launch only the v2 command.

# Native BFCL development pilot: prepared and frozen

This stage uses **original BFCL questions**, not generated table tasks. The model
must generate a full function-call response, including function name, arguments and
syntax. All 250 selected native records match the installed source entries exactly.
Original user messages and candidate functions are preserved; prompts use the official
BFCL formatter/language hints and each model's chat template.

## What is ready

- **50 native dev questions:** 10 simple Python, 10 live simple, 30 live multiple.
- **200 native test questions reserved:** 50/50/100, with source groups disjoint
  from dev and from excluded historical groups. Test generation is disabled.
- One supplied function tests arguments; several candidates test selection plus arguments.
- Python: CF, L2R, gold-free NPF (predicted name prefix, then CF). JSON: CF/L2R.
- LLaDA and Dream: 500 total diffusion completions; fresh Qwen2.5 reference: 100.
- All diffusion runs fill **384 output tokens**, one/full forward pass, before
  EOS cropping. Common length comes from dev references, not per-question gold spans.
- 24 decoder/controller tests and 30 scoring-adapter checks passed. Known native
  references are checked against the full answer sets. All three real tokenizer
  control-token IDs and all local weight shards are verified.
- GPU preflights were exercised with mocked CUDA. The actual coordinator has no
  CUDA device. No native model generations have been launched by the assistant.

## Run on the GPU host

```bash
cd /data/rbg/users/linrui/llada
bash experiments/bfcl/final_stage/native/run_dev.sh --gpus 0,2,3,4,5,6,7
```

Any smaller nonempty GPU list works (for example `--gpus 2,3`); the seven fixed
workers queue automatically. Repeating the command resumes completed predictions.
Device indices are execution metadata and can change between attempts. All formats/
policies of a question stay in one worker. Use a persistent terminal session.

Outputs: `results/bfcl_final/native_v1/traces/` and timestamped `logs/`.
The expected dev total is **600 completions**, not 600 independent questions.
This command does not run the 200-question held-out experiment.

## Native scoring issues found before generation

The pinned official JSON regex parser rejects valid calls with nested arrays of
item dictionaries (exposed by original dev question `live_multiple_64-26-0`).
Python uses the unchanged official parser/AST checker. JSON stores both a strict
whole-JSON-reader/official-AST score and the unmodified official-pipeline score.
The strict reader is an explicitly disclosed adapter, not the identical official
JSON parser pipeline. No malformed output is repaired to improve accuracy.

49/50 native dev reference calls pass the checker in both representations. The
original answer key for `live_simple_106-63-0` has two required array arguments with
an empty set of accepted values, making it unsatisfiable under the pinned checker.
The original question/labels remain unchanged and the record remains included.
Its rejection must be flagged as a benchmark annotation issue, not solely a model
argument error. Its intended empty-array rendering is used only for length coverage.

## After the pilot

Run official-environment verification and complete dev scoring:

```bash
PYTHONNOUSERSITE=1 /data/rbg/users/linrui/venvs/bfcl-eval-2026.3.23/bin/python \
  -m experiments.bfcl.final_stage.native.evaluate
```

Inspect correctness, serialization errors, EOS/truncation, NPF boundaries/spill,
actual outputs and runtime. Then freeze a separate native main protocol using the
already reserved test IDs. Native single-turn function selection is not a dependent
multi-turn tool chain; that requires a later official stateful interaction harness.

[Literal native inputs/references](dev_examples.md),
[development protocol](../../../experiments/bfcl/final_stage/native/DEV_PROTOCOL.md),
[launch instructions](../../../experiments/bfcl/final_stage/native/README.md),
[main proposal](../../../experiments/bfcl/final_stage/native/MAIN_PLAN.md),
[source/provenance](source_provenance.json), [input identity audit](native_question_audit.json),
[split](split_manifest.json), [reference QA](dev_gold_checks.json),
[scorer checks](scorer_validation_final.json), [control-token audit](stop_token_audit.json).

Native dev freeze SHA256: `68f895eca0d4258d2202343e51be93a83877f4456e346f7fc11ed6161d9fdf72`.
The completed BFCL-derived synthetic study and its freeze still verify unchanged.
