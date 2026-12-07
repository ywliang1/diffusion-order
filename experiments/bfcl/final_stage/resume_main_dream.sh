#!/usr/bin/env bash
# Resume only the two incomplete main-study workers on their original GPU indices.
set -euo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "$SCRIPT_DIR/../../.." && pwd)"
cd -- "$PROJECT_ROOT"
CHECK_ONLY=0
case "${1:-}" in
    --check) CHECK_ONLY=1; shift ;;
    --help|-h)
        printf '%s\n' 'Usage: bash experiments/bfcl/final_stage/resume_main_dream.sh [--check]' \
            'Resumes Dream shard 0 on visible GPU 4 and shard 1 on visible GPU 5.' \
            'No other GPU is accessed. Completed predictions are retained.'
        exit 0 ;;
esac
if (($#)); then printf 'Unexpected argument: %s\n' "$1" >&2; exit 2; fi
PYTHON_BIN="${BFCL_PILOT_PYTHON:-$PROJECT_ROOT/.venv/bin/python}"
[[ -x "$PYTHON_BIN" ]] || { printf 'Missing Python: %s\n' "$PYTHON_BIN" >&2; exit 2; }
export PYTHONNOUSERSITE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
for SHARD in 0 1; do
    GPU=$((4 + SHARD))
    "$PYTHON_BIN" -u -m experiments.bfcl.final_stage.main.run run \
        --model dream --gpu "$GPU" --shard-index "$SHARD" --trace main --check
done
if ((CHECK_ONLY)); then exit 0; fi
mkdir -p results/bfcl_final/main_v1/logs
STAMP="$(date -u +%Y%m%dT%H%M%SZ)-$$"
PIDS=() LOGS=()
cleanup() {
    trap - INT TERM
    for PID in $(jobs -pr); do kill -TERM "$PID" 2>/dev/null || true; done
    wait || true
    exit 130
}
trap cleanup INT TERM
for SHARD in 0 1; do
    GPU=$((4 + SHARD))
    LOG="results/bfcl_final/main_v1/logs/main-dream-shard${SHARD}-resume-${STAMP}.log"
    "$PYTHON_BIN" -u -m experiments.bfcl.final_stage.main.run run \
        --model dream --gpu "$GPU" --shard-index "$SHARD" --trace main > "$LOG" 2>&1 &
    PIDS+=("$!") LOGS+=("$LOG")
    printf 'Resuming Dream shard %s on cuda:%s; PID %s; log: %s\n' "$SHARD" "$GPU" "$!" "$LOG"
done
FAILED=0
for SHARD in 0 1; do
    if wait "${PIDS[$SHARD]}"; then
        printf 'Finished Dream shard %s\n' "$SHARD"
    else
        printf 'FAILED Dream shard %s; inspect %s\n' "$SHARD" "${LOGS[$SHARD]}" >&2
        FAILED=1
    fi
done
trap - INT TERM
if ((FAILED)); then exit 1; fi
"$PYTHON_BIN" - <<'PY'
import json
from experiments.bfcl.final_stage.main.prepare import OUT, EXPECTED_DECODES
from experiments.bfcl.final_stage.main.run import records, trace_stem
for model in ('llada', 'dream'):
    found, expected = records(model, 'main')
    assert len(found) == len(expected) == EXPECTED_DECODES
    for shard in range(4):
        state = json.loads((OUT / 'traces' / f'{trace_stem(model, "main", shard)}.state.json').read_text())
        assert state['status'] == 'complete' and state['completed_rows'] == 2400
    print(f'Confirmed {model}: {len(found)}/{len(expected)} saved decodes.', flush=True)
print('All 19200 decodes are present; ready for the frozen official analysis.', flush=True)
PY
