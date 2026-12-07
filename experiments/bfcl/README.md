# BFCL: fresh final-stage workspace

Start with [the survey and execution plan](../../docs/bfcl_survey_and_final_stage.md).

The new study starts fresh: no historical predictions, scores, or conclusions enter its
analysis. Historical prepared question IDs serve only as exclusion metadata. All models,
reference baselines, conditions and metrics will be newly run under a new frozen protocol.

## Directory layout

```text
bfcl/
  inventory.py           # read-only installed-data / eligible-ID inventory
  final_stage/           # active workspace for the new study
    README.md            # implementation stages and deliverables
    exposure.json        # manually inspected prompts reserved for development
  archive/stage4/        # historical code, six configs, and protocols; byte-preserved
    MANIFEST.json        # original locations and SHA-256 hashes
  lenient.py             # historical-test import shim only
```

The BFCL-derived matched dependency pilot, calibration and frozen 400-state main
study are complete, including 19,200 decodes and official/statistical analysis. See
[the completed study](../../results/bfcl_final/main_v1/report.md). Native BFCL
development is complete: 50 original dev questions, all 600 full-response
CF/L2R/Python NPF and fresh AR completions, and scoring/trace checks. Another 200 test
questions remain reserved and ungenerated. See
[the native runner](final_stage/native_v2/README.md) and [native inputs/status](../../results/bfcl_final/native_v2/report.md).
**The native main study is now frozen and ready:** [runner and command](final_stage/native_main/README.md),
[preregistration](final_stage/native_main/PREREG.md). It uses the same 200 questions
reserved before dev, with 2,400 fresh completions across eight workers. No native
main model outputs have been generated during preparation. The development runner
keeps its original test-generation guard; the separate `native_main` runner enables
only the frozen main split.

The old `exp.py`, `prep.py`, `score.py`, `analyze.py`, `ar.py`, and parser implementation
are archived. Root `PREREG.md` and `DECISIONS.md` were historical protocols and are now
archived too. The controlled study has its own completed held-out protocol; the
native BFCL main now has its own frozen protocol. The survey's later robustness and
multi-turn proposals remain unexecuted. Original historical results
remain in `results/bfcl/`.

## Current native main command

```sh
bash experiments/bfcl/final_stage/native_main/run_main.sh --gpus 0,1,2,3,4,5,6,7
```

Any smaller nonempty GPU list also works; the launcher queues the fixed workers and
supports resumption on different devices. This generates 2,400 new completions on
200 actual BFCL held-out questions; estimated time is roughly 10 hours on eight
A6000s. The completed 600-completion development run is kept separately.

## Inventory command (provenance)

```sh
PYTHONNOUSERSITE=1 /data/rbg/users/linrui/venvs/bfcl-eval-2026.3.23/bin/python \
  -m experiments.bfcl.inventory --output docs/bfcl_inventory.json
```

This command does not import a model, run generation, or score historical outputs.
`--include-legacy-traces` is an optional provenance-audit mode, excluded from the fresh
inventory workflow. A native dev/test split must be fixed before those new generations.

The active generation environment remains `.venv`; the pinned BFCL environment is
separate because its dependencies differ. A later implementation must keep that boundary.

New results must use `results/bfcl_final/` (or another explicitly versioned fresh directory).
No files from `results/bfcl/traces/` or `results/bfcl/scores/` are inputs to the new analysis.
