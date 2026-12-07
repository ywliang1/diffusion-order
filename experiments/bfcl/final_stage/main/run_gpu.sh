#!/usr/bin/env bash
# Launch four independent source shards per model on eight visible GPUs.
set -euo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "$SCRIPT_DIR/../../../.." && pwd)"
cd -- "$PROJECT_ROOT"
GPU_LIST=0,1,2,3,4,5,6,7 TRACE=main EXPECT_GPU='' CHECK_ONLY=0
usage() {
    cat <<'EOF'
Usage: bash experiments/bfcl/final_stage/main/run_gpu.sh [options]
  --gpus LIST         Eight unique visible GPU indices (default: 0,1,2,3,4,5,6,7)
  --trace NAME        Output/resume identity (default: main)
  --expect-gpu TEXT   Require this substring in every GPU name
  --check             Preflight all workers; no model weights loaded
  --help              Show help
First four GPUs run LLaDA shards 0..3; last four run Dream shards 0..3.
Each worker: 100 held-out states, 2400 decodes. Total: 19200 decodes.
BFCL_PILOT_PYTHON overrides repository .venv/bin/python.
CUDA_VISIBLE_DEVICES is honored. Rerun the identical command to resume.
EOF
}
while (($#)); do
    case "$1" in
        --gpus|--trace|--expect-gpu)
            if (($# < 2)); then printf 'Missing value: %s\n' "$1" >&2; exit 2; fi
            case "$1" in
                --gpus) GPU_LIST="$2" ;; --trace) TRACE="$2" ;; --expect-gpu) EXPECT_GPU="$2" ;;
            esac
            shift 2 ;;
        --check) CHECK_ONLY=1; shift ;;
        --help|-h) usage; exit 0 ;;
        *) printf 'Unknown option: %s\n' "$1" >&2; usage >&2; exit 2 ;;
    esac
done
[[ "$TRACE" =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]] || { printf 'Invalid trace\n' >&2; exit 2; }
[[ "$GPU_LIST" =~ ^[0-9]+(,[0-9]+){7}$ ]] || { printf 'Provide eight comma-separated GPU indices\n' >&2; exit 2; }
IFS=',' read -r -a DEVICES <<< "$GPU_LIST"
PYTHON_BIN="${BFCL_PILOT_PYTHON:-$PROJECT_ROOT/.venv/bin/python}"
[[ -x "$PYTHON_BIN" ]] || { printf 'Missing Python: %s\n' "$PYTHON_BIN" >&2; exit 2; }
export PYTHONNOUSERSITE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
"$PYTHON_BIN" - "$GPU_LIST" "$EXPECT_GPU" <<'PYCODE'
from types import SimpleNamespace
import sys
from experiments.bfcl.final_stage.main.run import preflight, SHARDS_PER_MODEL
indices = [int(s) for s in sys.argv[1].split(',')]
if len(indices) != 8 or len(set(indices)) != 8 or SHARDS_PER_MODEL != 4:
    raise SystemExit('Exactly eight unique GPUs and four shards/model are required')
for worker, gpu in enumerate(indices):
    preflight(SimpleNamespace(model='llada' if worker < 4 else 'dream',
        gpu=gpu, shard_index=worker % 4, expect_gpu=sys.argv[2]))
print('All eight worker preflights passed; 19200 total held-out decodes.', flush=True)
PYCODE
if ((CHECK_ONLY)); then exit 0; fi
mkdir -p results/bfcl_final/main_v1/logs
STAMP="$(date -u +%Y%m%dT%H%M%SZ)-$$"
PIDS=() LABELS=() LOGS=()
cleanup() {
    trap - INT TERM
    for PID in $(jobs -pr); do kill -TERM "$PID" 2>/dev/null || true; done
    wait || true
    exit 130
}
trap cleanup INT TERM
for WORKER in {0..7}; do
    NAME=llada
    if ((WORKER >= 4)); then NAME=dream; fi
    SHARD=$((WORKER % 4))
    GPU="${DEVICES[$WORKER]}"
    LABEL="${NAME}-shard${SHARD}"
    LOG="results/bfcl_final/main_v1/logs/${TRACE}-${LABEL}-${STAMP}.log"
    "$PYTHON_BIN" -u -m experiments.bfcl.final_stage.main.run run \
        --model "$NAME" --gpu "$GPU" --shard-index "$SHARD" --trace "$TRACE" \
        --expect-gpu "$EXPECT_GPU" > "$LOG" 2>&1 &
    PIDS+=("$!") LABELS+=("$LABEL") LOGS+=("$LOG")
    printf 'Started %s on cuda:%s (PID %s); log: %s\n' "$LABEL" "$GPU" "$!" "$LOG"
done
FAILED=0
for WORKER in {0..7}; do
    if wait "${PIDS[$WORKER]}"; then
        printf 'Finished %s\n' "${LABELS[$WORKER]}"
    else
        printf 'FAILED %s; inspect %s\n' "${LABELS[$WORKER]}" "${LOGS[$WORKER]}" >&2
        FAILED=1
    fi
done
trap - INT TERM
if ((FAILED)); then exit 1; fi
"$PYTHON_BIN" - "$TRACE" <<'PYCODE'
import json
import sys
from experiments.bfcl.final_stage.main.prepare import OUT, EXPECTED_DECODES
from experiments.bfcl.final_stage.main.run import records, trace_stem, SHARDS_PER_MODEL
trace = sys.argv[1]
for model in ('llada', 'dream'):
    found, expected = records(model, trace)
    assert len(found) == len(expected) == EXPECTED_DECODES
    for shard in range(SHARDS_PER_MODEL):
        stem = trace_stem(model, trace, shard)
        state = json.loads((OUT / 'traces' / f'{stem}.state.json').read_text())
        assert state['status'] == 'complete' and state['completed_rows'] == EXPECTED_DECODES // SHARDS_PER_MODEL
    print(f'Confirmed {model}: {EXPECTED_DECODES}/{EXPECTED_DECODES} unique completed decodes.', flush=True)
PYCODE
printf '\nAll eight shards complete. Outputs: results/bfcl_final/main_v1/\n'
