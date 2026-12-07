# Larger-table development calibration: complete

Both frozen GPU grids completed: 576/576 decodes per model, 1152 total. All expected
cells and commit-order checks passed, and the official BFCL AST checker agrees with
the runner. These are development observations, not held-out estimates.

| Rows | Model | One-hop PF/DF/CF | Two-hop PF | Two-hop DF | Two-hop CF |
|---:|---|---|---:|---:|---:|
| 16 | LLaDA | 32/32 each | 32/32 | 32/32 | 32/32 |
| 16 | Dream | 32/32 each | 32/32 | 30/32 | 32/32 |
| 32 | LLaDA | 32/32 each | 32/32 | 28/32 | 32/32 |
| 32 | Dream | 32/32 each | 30/32 | 29/32 | 32/32 |
| 64 | LLaDA | 32/32 each | 32/32 | 24/32 | 32/32 |
| 64 | Dream | 32/32 each | 32/32 | 22/32 | 30/32 |

The rule fixed before generation gives candidate sizes **32 and 64**, selecting the
smallest, **32**. Its schedule-averaged two-hop accuracies are 92/96 (95.8%) for LLaDA
and 91/96 (94.8%) for Dream; both one-hop controls are perfect. The larger observed
64-row gaps do not override this rule. Each size has eight independent sources;
layouts and schedules are repeated measurements within them.

Total wall times including loading were 25.3 minutes (LLaDA) and 35.9 minutes (Dream)
on NVIDIA RTX A6000 GPUs. At 32 rows, mean decode times were 2.23 and 2.88 seconds.
These measured times informed the full-study budget, without a runtime guarantee.

The user selected 400 new states for the main study and then made eight GPUs available.
See [main study instructions](../../../experiments/bfcl/final_stage/main/README.md).
The main study has its own data, preregistration, freeze and outcomes; development
traces are never added to the main statistical sample.

[Complete checked summary](dev-gpu-summary.json), [calibration protocol](../../../experiments/bfcl/final_stage/calibration/PROTOCOL.md).
