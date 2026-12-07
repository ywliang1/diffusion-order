#!/usr/bin/env bash
# Original BFCL questions, native free-form output, held-out main study.
set -euo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "$SCRIPT_DIR/../../../.." && pwd)"
cd -- "$PROJECT_ROOT"
if [[ "${1:-}" == --help || "${1:-}" == -h ]]; then
    printf '%s\n' 'Usage: bash experiments/bfcl/final_stage/native_main/run_main.sh [--gpus LIST] [--check]' \
        'Default GPUs: 0,1,2,3,4,5,6,7. Any nonempty subset works; workers queue automatically.' \
        'Runs 200 original native BFCL test questions: 2,000 diffusion decodes + 400 fresh AR reference decodes.' \
        'Requires the frozen native main protocol; repeating the command resumes saved work.'
    exit 0
fi
PYTHON_BIN="${BFCL_NATIVE_MAIN_PYTHON:-$PROJECT_ROOT/.venv/bin/python}"
export PYTHONNOUSERSITE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
exec "$PYTHON_BIN" -u -m experiments.bfcl.final_stage.native_main.launch "$@"
