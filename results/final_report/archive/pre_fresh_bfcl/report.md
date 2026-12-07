# Final-report figures and requested diagnostics

Computed from saved evaluation traces; no model generations were run. “Main” refers to
the synthetic evaluation split. BFCL uses `test-orig` and strict scores.

## (a) Target-row h copies among wrong two-hop DF answers

The denominator is all two-hop DF items with an incorrect **dependent** field.
The numerator is the subset whose dependent prediction, after the scoring convention's
whitespace stripping, equals the target row's `H`. The dependent can be `a` or `b`;
both directions and both layouts are included.

| Model | h copies / wrong dependent answers | Conditional share | All two-hop DF items |
|---|---:|---:|---:|
| LLaDA | 110/260 | 42.31% | 400 |
| Dream | 64/147 | 43.54% | 800 |

## (b) LLaDA Exp 4 CF position sensitivity

Remove every two-hop CF trace with direction `b` and output layout `ab`, regardless
of correctness. Retain **300 traces / 600 field observations /
100 source clusters**. Positive effects mean the right field is committed later.

| Estimator | All four cells | Excluding direction-b × layout-ab |
|---|---:|---:|
| Original report's source-averaged right − left rank contrast | +0.290 [+0.235, +0.345] | **+0.340 [+0.300, +0.380]** |
| Position coefficient adjusted for dependency role and field identity | +0.290 [+0.235, +0.345] | **+0.050 [+0.010, +0.100]** |

The first row follows the existing report's bootstrap definition exactly: within each
source, average right-field rank minus left-field rank across retained items, then
resample sources. It reproduces the published all-cell +0.290 [0.235, 0.345].

**The exclusion unbalances role and field identity across left/right positions.**
Consequently, the retained raw +0.340 contrast is not a position effect adjusted for those
factors. The second row estimates `rank ~ role_c + pos_c + field_c`, with each factor coded
±0.5, and bootstraps whole sources. Its +0.050 coefficient is the adjusted sensitivity result.
Every source has the same retained design matrix, so averaging source-wise OLS coefficients
is exactly equivalent to fitting the pooled coefficient; resampling source coefficients
is exactly equivalent to refitting the model after source resampling. This is a secondary
sensitivity analysis, not a revised preregistered verdict.

All intervals use 10,000 source-clustered percentile bootstrap resamples, seed 7331.

## (c) Dream BFCL argument errors, original schema, strict scoring

The denominator is **all 400 outputs per order**, including parse failures and other
errors. Numerators use the official strict scorer's `error_class == "argument_error"`.
These are not conditional rates among parseable outputs.

| Order | Argument errors / items | Rate | 95% item-bootstrap CI |
|---|---:|---:|---:|
| CF | 81/400 | 20.25% | [16.25, 24.25]% |
| L2R | 30/400 | 7.50% | [5.00, 10.25]% |

## (d) Source commits and reproducibility

Source checkout: **`fee38d30cef8b3380afd3cfd826ed60450bb2dfa`** on branch
**`phase2`**. There is no local branch named `main`;
no branch switch was performed. The new plotting/diagnostic edits are local working-tree
changes, not part of that existing commit. Their SHA-256 hashes and all input file hashes
are recorded in [diagnostics.json](diagnostics.json).

Recorded generation commits (the datasets were generated at different commits):

| Stage / trace | Model | Generation commit |
|---|---|---|
| `rq1/main` | `llada` | `450a96a2f15dafadd6b2e033d2f371f027aa48a0` |
| `rq1/main` | `dream` | `450a96a2f15dafadd6b2e033d2f371f027aa48a0` |
| `exp4/main` | `llada` | `e6dbb9ba49722736fb2e8fff94ad74a98b6ff091` |
| `exp4/main` | `dream` | `e6dbb9ba49722736fb2e8fff94ad74a98b6ff091` |
| `stage3/main-k2` | `llada` | `58d28a6abea7feba53afb3b992f540b51838211b` |
| `stage3/main-k2` | `dream` | `58d28a6abea7feba53afb3b992f540b51838211b` |
| `stage3/main-k3` | `llada` | `58d28a6abea7feba53afb3b992f540b51838211b` |
| `stage3/main-k3` | `dream` | `58d28a6abea7feba53afb3b992f540b51838211b` |
| `bfcl/test-orig` | `llada` | `976ebb8b1e421f3b16751a863f796404bb1a2c61` |
| `bfcl/test-orig` | `dream` | `d9d8bfa90e90aa44e2c2e06baf87016ff88da02a` |

Stage 3 rows above refer to the original `results/stage3` main runs, not the later rerun.
The manifest also retains each trace's `git_dirty` flags; a generation commit alone does
not capture uncommitted generation-time edits where those flags are true.

Reproduce from the repository root:

```sh
MPLCONFIGDIR=/tmp/llada-mpl .venv/bin/python -m experiments.final_report
```

## Figure files and ACL sizing

- [Task example PDF](../figures/task_example.pdf): exactly one ACL column, **7.7 cm** wide,
  with 8 pt or larger text. A two-hop item and its matched one-hop control use real V2
  values from LLaDA Exp 4 source 23 (`k35`; `a=coins`, `h=acre`, `b=dump`, `c=card`).
  Only the relevant anchor row and one mapping row are displayed. The one-hop mapping
  is inert filler from the same source (`d=earned | e=ptr`). Full prompts contain 128 rows
  in each table; rows are wrapped for the figure. Both answers are
  `{"a":"coins","b":"dump"}`, and both values start masked. The shared masked scaffold
  is printed once beneath the pair; `[M]` denotes one masked token. The control diagram
  branches from the query key directly to the two answer fields.
- [PF−DF gap PDF](../figures/pf_df_gap.pdf): exactly **13.6 cm**, or **0.85\textwidth**
  in the ACL template. It has no overall title, 8 pt or larger text, short
  token-count ticks, and legend entries “two-hop” / “one-hop control”. The one-token
  row-count note is printed once beneath both panels to avoid repeating a long tick label. Model labels
  identify two compact side-by-side panels. Intervals are 95% source-clustered bootstraps. Two-/three-token
  settings use LLaDA 64-row and Dream 16-row tables; one-token uses LLaDA 128 / Dream 16.

ACL sizes follow the [official style file](https://github.com/acl-org/acl-style-files/blob/master/acl.sty):
A4 with 2.5 cm margins gives 16 cm text width; the 0.6 cm gutter leaves 7.7 cm per column.
PDF page sizes are fixed rather than cropped, preserving font sizes on inclusion.

The task and gap figures use a compact paper layout with **DejaVu Serif**, matching the
actual embedded font in the SAPER paper's bar charts and cosine heatmap. Font references:
`/data/rbg/users/linrui/SAPER/protein_contrastive/bar_graphs/plot_all.py` and
`/data/rbg/users/linrui/SAPER/protein_contrastive/film_analysis/analyze_film.py`
(`plot_paper_figure`). The plots follow its 10 pt axis/model labels and 8 pt ticks/legend
hierarchy while preserving the minimum 8 pt requirement. The task table text also uses
DejaVu Serif; only the literal JSON scaffold uses DejaVu Sans Mono. Both use a muted
blue/rust palette, thin rules and gridlines, and shared legends or
scaffolds. The task PDF is 1.95 inches tall; the gap PDF is 2.40 inches tall,
with fixed physical header/footer margins so the data panels have more vertical room.
Point shapes and filled/open markers distinguish
the gap figure's primary conditions in grayscale. The task figure now uses the real
`coins → dump` source for readability; no new model generations were run. Numerical
estimates and confidence intervals are unchanged by styling. The other three figures
retain their previous STIX serif style and have not been regenerated in this update.

The remaining figures use the same 13.6 cm width and at least 8 pt text:
[rank by role/position](../figures/rank_role_position.pdf),
[BFCL errors](../figures/bfcl_errors.pdf), and
[BFCL commit heatmap](../figures/bfcl_commit_heatmap.pdf).

Suggested LaTeX inclusion (the gap figure spans the two-column float):

```latex
\begin{figure}[t]
  \centering
  \includegraphics[width=\columnwidth]{results/figures/task_example.pdf}
  \caption{Matched two-hop and one-hop lookup tasks in V2 format. Only selected
  rows are shown. The two-hop path links the prerequisite to the dependent;
  the control makes both values directly available. Both fields start masked
  in the shared JSON scaffold, where [M] denotes one masked token.}
  \label{fig:task}
\end{figure}

\begin{figure*}[t]
  \centering
  \includegraphics[width=0.85\textwidth]{results/figures/pf_df_gap.pdf}
  \caption{Prerequisite-first minus dependent-first accuracy on the dependent
  field, with 95\% source-clustered bootstrap intervals. One-token values use
  LLaDA 128-row and Dream 16-row tables; two-/three-token values use LLaDA 64-row
  and Dream 16-row tables.}
  \label{fig:pf-df-gap}
\end{figure*}
```
