#!/usr/bin/env bash
# Development calibration v1 only. Original pilot and held-out data are untouched.
set -euo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "$SCRIPT_DIR/../../../.." && pwd)"
cd -- "$PROJECT_ROOT"
GPU=0 MODEL=both TRACE=dev-gpu EXPECT_GPU='' CHECK_ONLY=0
usage() {
    cat <<'EOF'
Usage: bash experiments/bfcl/final_stage/calibration/run_gpu.sh [options]
  --gpu N             Visible CUDA device index (default: 0)
  --model NAME        both, llada, dream (default: both, sequential)
  --trace NAME        Output/resume identity (default: dev-gpu)
  --expect-gpu TEXT   Require substring in GPU name
  --check             Preflight only; no model weights loaded
  --help              Show help
Runs 16/32/64-row development tasks: 576 decodes/model, 1152 total.
BFCL_PILOT_PYTHON overrides repository .venv/bin/python.
CUDA_VISIBLE_DEVICES is honored. Rerun the identical command to resume.
EOF
}
while (($#)); do
    case "$1" in
        --gpu|--model|--trace|--expect-gpu)
            if (($# < 2)); then printf 'Missing value: %s\n' "$1" >&2; exit 2; fi
            case "$1" in
                --gpu) GPU="$2" ;; --model) MODEL="$2" ;;
                --trace) TRACE="$2" ;; --expect-gpu) EXPECT_GPU="$2" ;;
            esac
            shift 2 ;;
        --check) CHECK_ONLY=1; shift ;;
        --help|-h) usage; exit 0 ;;
        *) printf 'Unknown option: %s\n' "$1" >&2; usage >&2; exit 2 ;;
    esac
done
[[ "$GPU" =~ ^[0-9]+$ ]] || { printf 'Invalid GPU index\n' >&2; exit 2; }
[[ "$MODEL" =~ ^(both|llada|dream)$ ]] || { printf 'Invalid model\n' >&2; exit 2; }
[[ "$TRACE" =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]] || { printf 'Invalid trace\n' >&2; exit 2; }
PYTHON_BIN="${BFCL_PILOT_PYTHON:-$PROJECT_ROOT/.venv/bin/python}"
[[ -x "$PYTHON_BIN" ]] || { printf 'Missing Python: %s\n' "$PYTHON_BIN" >&2; exit 2; }
export PYTHONNOUSERSITE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
MODELS=("$MODEL")
if [[ "$MODEL" == both ]]; then MODELS=(llada dream); fi
ARGS=(--gpu "$GPU" --trace "$TRACE" --expect-gpu "$EXPECT_GPU")
# Verify both selected snapshots/hardware before launching either model.
for NAME in "${MODELS[@]}"; do
    "$PYTHON_BIN" -u -m experiments.bfcl.final_stage.calibration.run run --model "$NAME" "${ARGS[@]}" --check
done
if ((CHECK_ONLY)); then exit 0; fi
mkdir -p results/bfcl_final/calibration_v1/logs
STAMP="$(date -u +%Y%m%dT%H%M%SZ)-$$"
for NAME in "${MODELS[@]}"; do
    LOG="results/bfcl_final/calibration_v1/logs/${TRACE}-${NAME}-${STAMP}.log"
    printf '\nRunning %s on cuda:%s; log: %s\n' "$NAME" "$GPU" "$LOG"
    "$PYTHON_BIN" -u -m experiments.bfcl.final_stage.calibration.run run \
        --model "$NAME" "${ARGS[@]}" 2>&1 | tee "$LOG"
    "$PYTHON_BIN" - "$TRACE" "$NAME" <<'PY'
import json
import sys
from experiments.bfcl.final_stage.calibration.prepare import OUT
from experiments.bfcl.final_stage.calibration.run import records
trace, model = sys.argv[1:]
state = json.loads((OUT / 'traces' / f'{trace}-{model}.state.json').read_text())
found, expected = records(model, trace)
if state['status'] != 'complete' or state['completed_rows'] != 576 or len(found) != len(expected) or len(found) != 576:
    raise SystemExit(f'STOP: incomplete {model} calibration')
print(f'Confirmed {model}: 576/576 completed decodes.', flush=True)
PY
done
printf '\nCalibration generation finished. Outputs: results/bfcl_final/calibration_v1/\n'
