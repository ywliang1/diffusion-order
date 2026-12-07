# Original native BFCL questions: development pilot

**Superseded before generation:** the user requested eight workers. Use
[native_v2](../native_v2/README.md), which keeps the same questions and scientific
methods with 3 LLaDA / 4 Dream / 1 Qwen workers. This seven-worker version and its
freeze are preserved for provenance; do not run both versions.

This workspace uses **BFCL's actual questions and function documentation**. It does
not generate new scenarios, values or matched one-/two-hop controls. The earlier
BFCL-derived synthetic study is separate and remains unchanged.

Original native entries and hashes are saved with every selected question. The model
generates the **whole response**, including the function name, arguments, brackets
and other syntax. There is no supplied tool-call scaffold or gold argument boundary.
See [DEV_PROTOCOL.md](DEV_PROTOCOL.md) and [input/reference examples](../../../../results/bfcl_final/native_v1/dev_examples.md).

## Fixed split and task structure

| Category | Native task | Dev | Reserved test |
|---|---|---:|---:|
| `simple_python` | One supplied function; fill arguments | 10 | 50 |
| `live_simple` | Community requests with one supplied function | 10 | 50 |
| `live_multiple` | Choose a function, then supply its arguments | 30 | 100 |

One question per source group; all related variants are excluded from the other split.
Historical IDs and their related source groups are excluded. Context checks precede
selection. Questions and candidate functions are never truncated or rewritten.
This source-balanced subset is not the full BFCL leaderboard aggregate.

## Decoding

| Policy | Generated sequence | Format |
|---|---|---|
| L2R | Fill response tokens from left to right | Python, JSON |
| CF | Fill the most confident remaining token | Python, JSON |
| NPF | Predict a function-name prefix left to right through `(`, then use CF | Python |
| AR reference | Fresh greedy Qwen2.5-7B-Instruct output with caching | Python, JSON |

NPF uses the model's own predicted prefix, including wrong names; it never reads gold
names or spans. Joint token decoding detects the boundary and logs tokens that also
contain argument characters. Failure to produce a prefix falls back to L2R and is
retained. There is no PF/DF role intervention in these native single-turn questions.

The common **384-token** development canvas comes from dev reference coverage with
an EOS/margin allowance. All diffusion policies commit all 384 slots, one/full pass,
then cut at the first final EOS position. This avoids stopping CF on an early EOS
commit and keeps its forward budget equal to L2R/NPF. AR is an accuracy reference,
with a different compute profile. Record truncation, EOS and prefix behavior on dev.

## Run

On a GPU host, using the currently available indices:

```bash
cd /data/rbg/users/linrui/llada
bash experiments/bfcl/final_stage/native/run_dev.sh --gpus 0,2,3,4,5,6,7
```

This runs **500 diffusion completions plus 100 fresh AR reference completions** on
50 original dev questions. It does **not** generate held-out test predictions.
Three shards per diffusion model and one AR shard are queued onto the GPU list.
With all seven GPUs they run concurrently. Any smaller list works, for example:

```bash
bash experiments/bfcl/final_stage/native/run_dev.sh --gpus 2,3
```

Use `--check` for GPU/artifact preflight only. Repeating the command resumes saved
work; completed shards skip loading weights. GPU indices can change between attempts
without changing the scientific contract, and actual hardware is recorded. Only one
worker per selected GPU runs at a time. Prefer the same GPU type across the study.
Use a persistent terminal. The launcher prints timestamped log paths under
`results/bfcl_final/native_v1/logs/`; traces/state/attempt metadata are under `traces/`.

## Score after development generation

```bash
PYTHONNOUSERSITE=1 /data/rbg/users/linrui/venvs/bfcl-eval-2026.3.23/bin/python \
  -m experiments.bfcl.final_stage.native.evaluate
```

This verifies the pinned native dataset and scorer provenance and requires every
expected dev run. It writes `dev_scores.jsonl`, `dev_summary.json` and
`dev_quality_notes.json`. The full native answer sets determine correctness; rendered
references are only for software validation and output-length coverage.

Two issues were caught before generation and are disclosed in the protocol:

- The pinned official JSON regex parser rejects valid nested arrays of dictionaries.
  JSON therefore reports **both** a strict-JSON-reader/official-AST score and the
  unmodified official-pipeline score. Python uses the unchanged official pipeline.
- One original dev answer key has required arrays with no accepted values. The
  question and original label are retained, flagged in QA and included in official
  scores. Its inevitable label rejection must not be called a decoder reasoning error.

No outputs are repaired and no question is dropped to improve accuracy. Scorer
exceptions stop evaluation rather than being counted as model argument mistakes.

## After the pilot

Inspect format failures, EOS/truncation, NPF boundaries and fallback, runtime, model
outputs and native annotation issues. Then freeze a **separate native main protocol**
on the 200 reserved test IDs. Main generation is currently disabled. See
[MAIN_PLAN.md](MAIN_PLAN.md). Multi-turn evaluation requires a later stateful tool loop.
