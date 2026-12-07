#!/usr/bin/env bash
# Run the frozen, development-only BFCL-derived pilot on one GPU.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "$SCRIPT_DIR/../../.." && pwd)"
cd -- "$PROJECT_ROOT"

usage() {
    cat <<'EOF'
Usage: bash experiments/bfcl/final_stage/run_stage1_gpu.sh [options]
  --gpu N             Visible CUDA device index (default: 0)
  --model NAME        both, llada, or dream (default: both; sequential)
  --trace NAME        Output/resume identity (default: dev-gpu)
  --expect-gpu TEXT   Require this substring in the GPU name
  --check             Run preflight without loading model weights or decoding
  --help              Show this message

BFCL_PILOT_PYTHON overrides the default repository .venv/bin/python.
CUDA_VISIBLE_DEVICES is honored; --gpu indexes the visible devices.
Rerun the same command to resume. Keep the device and other settings identical.
EOF
}

GPU=0
MODEL=both
TRACE=dev-gpu
EXPECT_GPU=''
CHECK_ONLY=0
while (($#)); do
    case "$1" in
        --gpu|--model|--trace|--expect-gpu)
            if (($# < 2)); then printf 'Missing value for %s\n' "$1" >&2; exit 2; fi
            case "$1" in
                --gpu) GPU="$2" ;;
                --model) MODEL="$2" ;;
                --trace) TRACE="$2" ;;
                --expect-gpu) EXPECT_GPU="$2" ;;
            esac
            shift 2 ;;
        --check) CHECK_ONLY=1; shift ;;
        --help|-h) usage; exit 0 ;;
        *) printf 'Unknown option: %s\n' "$1" >&2; usage >&2; exit 2 ;;
    esac
done
[[ "$GPU" =~ ^[0-9]+$ ]] || { printf 'GPU must be a nonnegative integer.\n' >&2; exit 2; }
[[ "$MODEL" =~ ^(both|llada|dream)$ ]] || { printf 'Model must be both, llada, or dream.\n' >&2; exit 2; }
[[ "$TRACE" =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]] || { printf 'Invalid trace name.\n' >&2; exit 2; }

PYTHON_BIN="${BFCL_PILOT_PYTHON:-$PROJECT_ROOT/.venv/bin/python}"
[[ -x "$PYTHON_BIN" ]] || { printf 'Python is not executable: %s\n' "$PYTHON_BIN" >&2; exit 2; }
export PYTHONNOUSERSITE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false

# Do not regenerate or refreeze fixtures here. A mismatch must stop the run.
"$PYTHON_BIN" - "$GPU" "$EXPECT_GPU" "$MODEL" <<'PY'
import json
import sys
import torch
from experiments.bfcl.final_stage.stage1 import OUT, sha
from experiments.bfcl.final_stage.stage1_run import code_hashes
from dlm.models import REVISIONS, snapshot_revision

gpu, expected_name, selected = int(sys.argv[1]), sys.argv[2], sys.argv[3]
freeze = json.loads((OUT / 'pilot_freeze.json').read_text())
if freeze['code_sha256'] != code_hashes():
    raise SystemExit('STOP: source differs from the pilot freeze; record an amendment before changing it.')
for name, expected in freeze['data_sha256'].items():
    if sha(OUT / name) != expected:
        raise SystemExit(f'STOP: frozen fixture changed: {name}')
models = ('llada', 'dream') if selected == 'both' else (selected,)
for model in models:
    if snapshot_revision(model) != REVISIONS[model]['revision'] or freeze['models'][model] != REVISIONS[model]['revision']:
        raise SystemExit(f'STOP: pinned {model} weights are missing or changed.')
if not torch.cuda.is_available() or gpu >= torch.cuda.device_count():
    raise SystemExit(f'STOP: CUDA device {gpu} is unavailable; run this launcher on a GPU host.')
name = torch.cuda.get_device_name(gpu)
torch.cuda.set_device(gpu)
if expected_name and expected_name not in name:
    raise SystemExit(f'STOP: expected GPU containing {expected_name!r}; found {name!r}.')
if not torch.cuda.is_bf16_supported(including_emulation=False):
    raise SystemExit('STOP: the selected host does not support native bf16; use the intended pilot hardware.')
manifest = json.loads((OUT / 'manifest.json').read_text())
print(f'Preflight passed: {name}, cuda:{gpu}, bf16; models={",".join(models)}', flush=True)
print(f'{manifest["expected_decodes_per_model"]} decodes/model; development fixtures only.', flush=True)
print(f'Freeze SHA256: {sha(OUT / "pilot_freeze.json")}', flush=True)
PY

if ((CHECK_ONLY)); then exit 0; fi
mkdir -p results/bfcl_final/stage1/logs
MODELS=("$MODEL")
if [[ "$MODEL" == both ]]; then MODELS=(llada dream); fi
EXTRA_ARGS=()
if [[ -n "$EXPECT_GPU" ]]; then EXTRA_ARGS+=(--expect-gpu "$EXPECT_GPU"); fi
STAMP="$(date -u +%Y%m%dT%H%M%SZ)-$$"
for NAME in "${MODELS[@]}"; do
    LOG="results/bfcl_final/stage1/logs/${TRACE}-${NAME}-${STAMP}.log"
    printf '\nRunning %s on cuda:%s; log: %s\n' "$NAME" "$GPU" "$LOG"
    "$PYTHON_BIN" -u -m experiments.bfcl.final_stage.stage1_run run \
        --model "$NAME" --device "cuda:$GPU" --dtype bfloat16 --trace "$TRACE" \
        "${EXTRA_ARGS[@]}" 2>&1 | tee "$LOG"
    "$PYTHON_BIN" - "$TRACE" "$NAME" <<'PY'
import json
import sys
from experiments.bfcl.final_stage.stage1 import OUT

trace, model = sys.argv[1:]
state = json.loads((OUT / 'traces' / f'{trace}-{model}.state.json').read_text())
expected = state['contract']['expected_rows']
if state['status'] != 'complete' or state['completed_rows'] != expected or expected != 192:
    raise SystemExit(f'STOP: incomplete {model} pilot: {state}')
print(f'Confirmed {model}: {expected}/{expected} completed decodes.', flush=True)
PY
done
printf '\nPilot generation finished. Traces and completion states: results/bfcl_final/stage1/traces/%s-*\n' "$TRACE"
