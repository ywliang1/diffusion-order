# Main study: complete and analyzed

**All eight shards completed: 19,200/19,200 decodes**, 9600 per model over 400
independent held-out states at the preselected 32-row difficulty. No additional GPU
runs are needed for this controlled main study. All expected run IDs, frozen metadata,
code/data hashes, token commitment counts and PF/DF order constraints passed checks.

The official BFCL AST scorer checked all 19,200 calls, with zero parse failures,
and agrees with the runner's full-call scores. The frozen paired bootstrap analysis
also completed (10,000 resamples of whole sources within anchor-position strata).

## Primary result

The contrast is `(PF − DF)two-hop − (PF − DF)one-hop` for dependent-price accuracy,
with layouts averaged within each source. Positive values indicate a larger
prerequisite-first benefit for the two-hop task.

| Model | Effect (percentage points) | 95% CI | Adjusted 97.5% CI |
|---|---:|---|---|
| LLaDA | +4.31 | [3.00, 5.69] | [2.81, 5.94] |
| Dream | +6.00 | [4.56, 7.56] | [4.38, 7.75] |

Both adjusted intervals are above zero, meeting the preregistered support criterion
for the two model-specific primary contrasts. Adjusted intervals account for the
family of two primary comparisons. These are approximate bootstrap intervals.

## Dependent-price accuracy

| Model | Task | PF | DF | CF |
|---|---|---:|---:|---:|
| LLaDA | One-hop | 100.00% | 100.00% | 100.00% |
| LLaDA | Two-hop | 100.00% | 95.69% | 100.00% |
| Dream | One-hop | 99.94% | 99.88% | 99.81% |
| Dream | Two-hop | 100.00% | 93.94% | 99.94% |

Full-call accuracies equal the price accuracies in these cells. Secondary error
analysis: among two-hop DF wrong-price outputs, **69/69 (100%)** for LLaDA and
**72/97 (74.2%)** for Dream copy the target order's historical price. All these wrong
prices are numeric; 25 of Dream's wrong-price cases also have the wrong symbol.
These are descriptive mechanism findings, not additional primary tests.

## Recovery and provenance

Dream shards 0/1 initially stopped with unspecified CUDA launch failures, after
819/824 decodes. They resumed on their original visible GPUs 4/5 and completed.
All **16,043 predictions saved before recovery are retained byte for byte**. No
sources or outcomes were dropped, no frozen code/settings were changed, and no
interim statistical analysis was performed. Original errors and recovery attempts
are preserved in `logs/`; the earlier incomplete audit remains as a historical record.

These are BFCL-derived scaffolded argument-completion tasks from one API family,
not native BFCL benchmark questions or leaderboard scores. The primary result
supports the dependency-sensitive order effect within this design. Native BFCL
generalization and an autoregressive reference remain separate later experiments.

[Generated statistical report](main-report.md), [complete estimates and secondary results](main-summary.json),
[final completion/retention audit](completion_audit_final.json), [initial recovery audit](completion_audit.json),
[frozen preregistration](../../../experiments/bfcl/final_stage/main/PREREG.md).

Main freeze SHA256: `0d354f4f96473319e0b88377f52f3ede0b20d355859d539eef8100761fec2e45`.
Base commit: `fee38d30cef8b3380afd3cfd826ed60450bb2dfa` (dirty checkout; exact code hashes are in the freeze).
