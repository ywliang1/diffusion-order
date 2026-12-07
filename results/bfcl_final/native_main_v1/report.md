# Native BFCL held-out single-turn results

All 2,400 completions on 200 original BFCL questions are complete and scored. All policies generate the whole response. This is a source-grouped subset, not the full leaderboard or a dependent tool-chain evaluation.

| Model | Python CF | Python L2R | Python NPF |
|---|---:|---:|---:|
| llada | 77.5% | 55.0% | 74.0% |
| dream | 37.0% | 66.0% | 65.0% |
| qwen | — | 80.5% (AR) | — |

## Primary paired comparisons

All effects are first policy minus second in percentage points. The bootstrap resamples whole source groups within category strata, retaining the fixed 50/50/100 mixture. The exact paired tests and adjusted intervals account for six primary comparisons.

| Comparison | Difference (pp) | 95% CI | Adjusted 99.1667% CI | Adjusted exact p |
|---|---:|---|---|---:|
| llada/python/CF-L2R | 22.50 | [15.00, 30.00] | [12.50, 32.50] | 2.245e-07 |
| llada/python/NPF-CF | -3.50 | [-9.00, 2.00] | [-11.00, 4.00] | 1 |
| llada/python/NPF-L2R | 19.00 | [12.50, 25.50] | [10.50, 28.00] | 1.946e-07 |
| dream/python/CF-L2R | -29.00 | [-37.00, -21.00] | [-40.00, -18.00] | 8.67e-10 |
| dream/python/NPF-CF | 28.00 | [20.50, 35.50] | [17.50, 38.50] | 3.671e-10 |
| dream/python/NPF-L2R | -1.00 | [-5.50, 3.50] | [-7.00, 5.00] | 1 |

The exact paired test defines the preregistered familywise decision; bootstrap intervals are approximate. An inconclusive comparison is not evidence of equivalence.

## JSON accuracy

| Model | Policy | Strict JSON + official AST | Unmodified official JSON pipeline |
|---|---|---:|---:|
| llada | CF | 74.5% | 74.5% |
| llada | L2R | 80.0% | 79.5% |
| dream | CF | 70.0% | 73.0% |
| dream | L2R | 77.0% | 77.5% |
| qwen | AR | 81.5% | 81.0% |

Both JSON pipelines were frozen before test generation because the pinned official parser mishandles nested data. Python uses the original official parser and checker. The JSON parser routes have different tolerances; their difference is not solely semantic reasoning.

## Errors and limitations

| Model | Format | Policy | Parse error | Wrong function | Wrong count | Argument error | No EOS |
|---|---|---|---:|---:|---:|---:|---:|
| llada | python | CF | 11 | 1 | 6 | 27 | 0 |
| llada | python | L2R | 17 | 0 | 43 | 30 | 0 |
| llada | python | NPF | 8 | 7 | 6 | 31 | 0 |
| llada | json | CF | 12 | 3 | 6 | 30 | 0 |
| llada | json | L2R | 5 | 2 | 6 | 27 | 0 |
| dream | python | CF | 42 | 3 | 9 | 72 | 0 |
| dream | python | L2R | 36 | 2 | 3 | 27 | 0 |
| dream | python | NPF | 38 | 3 | 1 | 28 | 0 |
| dream | json | CF | 22 | 5 | 6 | 27 | 0 |
| dream | json | L2R | 5 | 4 | 5 | 32 | 0 |
| qwen | python | AR | 5 | 3 | 1 | 30 | 0 |
| qwen | json | AR | 3 | 5 | 3 | 26 | 0 |

Every error count above has denominator 200, including formatting failures and retained annotation defects. JSON error classes use the strict JSON reader; its original-pipeline correctness is reported separately. Checker error labels have precedence and can obscure additional mistakes. EOS and near-boundary counts, NPF switches/fallbacks/spill, runtime and per-category results are in [main_summary.json](main_summary.json). A near-boundary flag does not by itself establish truncation. Outputs are neither repaired nor reduced to their first call. NPF can commit initial argument characters in the token containing the opening parenthesis. Any native annotation defects found after completion remain in the official denominator and are listed in [main_quality_notes.json](main_quality_notes.json). These data do not isolate the synthetic prerequisite/dependent mechanism or evaluate stateful tool chains.

Source base commit: `fee38d30cef8b3380afd3cfd826ed60450bb2dfa`; the uncommitted source is identified by freeze SHA256 `cbc1ebbfb0629769952f340732c259baa4c8d8f3c366936d64429aea19f0d161`. See the summary for all code/data and trace provenance.
