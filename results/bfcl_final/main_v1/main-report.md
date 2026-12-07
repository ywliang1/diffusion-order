# Main BFCL-derived controlled study

400 independent held-out states; 9600 decodes per model. All expected cells and frozen metadata verified; official scoring checked.

## Primary dependent-price interaction

`(PF − DF)two-hop − (PF − DF)one-hop`, averaged over four layouts per source.

| Model | Estimate (pp) | 95% CI (pp) | Adjusted 97.5% CI (pp) | Positive adjusted interval |
|---|---:|---|---|---|
| llada | 4.31 | [3.00, 5.69] | [2.81, 5.94] | True |
| dream | 6.00 | [4.56, 7.56] | [4.38, 7.75] | True |

Intervals use the paired bootstrap of whole sources within anchor-position strata. Adjusted intervals cover the two primary model-specific contrasts. Crossing zero is inconclusive.

## Arm accuracy

| Model | Outcome | Hop | PF (%) | DF (%) | CF (%) |
|---|---|---|---:|---:|---:|
| llada | dependent_correct | 1 | 100.00 | 100.00 | 100.00 |
| llada | dependent_correct | 2 | 100.00 | 95.69 | 100.00 |
| llada | full_call_correct | 1 | 100.00 | 100.00 | 100.00 |
| llada | full_call_correct | 2 | 100.00 | 95.69 | 100.00 |
| dream | dependent_correct | 1 | 99.94 | 99.88 | 99.81 |
| dream | dependent_correct | 2 | 100.00 | 93.94 | 99.94 |
| dream | full_call_correct | 1 | 99.94 | 99.88 | 99.81 |
| dream | full_call_correct | 2 | 100.00 | 93.94 | 99.94 |

The JSON summary contains secondary contrasts, layout cells, parse failures and error patterns. These are controlled scaffolded tasks from one API family; they do not establish native BFCL generalization.
