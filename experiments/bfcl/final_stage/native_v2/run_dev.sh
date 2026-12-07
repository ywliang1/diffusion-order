#!/usr/bin/env bash
# Original BFCL questions, native free-form output, development only.
set -euo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "$SCRIPT_DIR/../../../.." && pwd)"
cd -- "$PROJECT_ROOT"
if [[ "${1:-}" == --help || "${1:-}" == -h ]]; then
    printf '%s\n' 'Usage: bash experiments/bfcl/final_stage/native_v2/run_dev.sh [--gpus LIST] [--check]' \
        'Default GPUs: 0,1,2,3,4,5,6,7. Any nonempty subset works; workers queue automatically.' \
        'Runs 50 original native BFCL dev questions: 500 diffusion decodes + 100 fresh AR reference decodes.' \
        'The 200-question held-out study is disabled until dev validation and a separate main freeze.'
    exit 0
fi
PYTHON_BIN="${BFCL_PILOT_PYTHON:-$PROJECT_ROOT/.venv/bin/python}"
export PYTHONNOUSERSITE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
exec "$PYTHON_BIN" -u -m experiments.bfcl.final_stage.native_v2.launch "$@"
