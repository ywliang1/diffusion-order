"""Final-report figures, requested diagnostics, and input provenance.

    MPLCONFIGDIR=/tmp/llada-mpl .venv/bin/python -m experiments.final_report

Uses existing main evaluation traces (BFCL: test-orig), without model generation.
"""
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from dlm import report, stats

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'results/final_report'


def load(relative):
    return report.read_required(ROOT / relative)


def h_copy(rows):
    failed = [r for r in rows if r['hop'] == 2 and r['order'] == 'DF' and not r['dependent_correct']]
    matches = 0
    for r in failed:
        dependent, = [f for f, role in r['roles'].items() if role == 'dependent']
        matches += r['fields'][dependent]['pred_raw'].strip() == r['target']['H'].strip()
    return dict(matches=int(matches), wrong_dependent=len(failed), share=matches / len(failed),
                total_two_hop_df=sum(r['hop'] == 2 and r['order'] == 'DF' for r in rows))


def position_effect(rows, exclude=False):
    """Original report contrast AND role/field-adjusted coefficient.

    Every retained source has the same design matrix. Therefore averaging the
    per-source OLS coefficients equals the pooled coefficient; bootstrapping
    those source coefficients exactly equals refitting after source resampling.
    Removing b/ab unbalances roles/fields across positions, so report both.
    """
    rows = [r for r in rows if r['hop'] == 2 and r['order'] == 'CF'
            and not (exclude and r['direction'] == 'b' and r['layout'] == 'ab')]
    sources = sorted({r['source_id'] for r in rows})
    raw, adjusted = [], []
    expected_design = None
    for source in sources:
        sub = sorted((r for r in rows if r['source_id'] == source),
                     key=lambda r: (r['direction'], r['layout']))
        differences, design, ranks = [], [], []
        for r in sub:
            right, = [f for f in ('A', 'B') if r['position'][f] == 'right']
            left, = [f for f in ('A', 'B') if r['position'][f] == 'left']
            differences.append(r['ranks'][right] - r['ranks'][left])
            for f in ('A', 'B'):
                design.append([1, .5 if r['roles'][f] == 'dependent' else -.5,
                               .5 if r['position'][f] == 'right' else -.5,
                               .5 if f == 'B' else -.5])
                ranks.append(r['ranks'][f])
        design = np.asarray(design)
        if expected_design is None:
            expected_design = design
        assert np.array_equal(design, expected_design), 'unequal source design'
        assert np.linalg.matrix_rank(design) == 4
        raw.append(float(np.mean(differences)))
        adjusted.append(float(np.linalg.lstsq(design, ranks, rcond=None)[0][2]))
    return dict(n_traces=len(rows), n_fields=2 * len(rows), n_sources=len(sources),
                raw_right_minus_left=stats.cluster_bootstrap(raw, sources),
                role_field_adjusted=stats.cluster_bootstrap(adjusted, sources))


def argument_errors(rows, order):
    sub = [r for r in rows if r['schema'] == 'original' and r['order'] == order]
    assert len(sub) == 400 and len({r['item'] for r in sub}) == 400
    n = sum(r['error_class'] == 'argument_error' for r in sub)
    return dict(errors=n, items=len(sub), rate=n / len(sub),
                ci=stats.cluster_bootstrap([r['error_class'] == 'argument_error' for r in sub],
                                           [r['item'] for r in sub]))


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def provenance():
    paths = [f'results/{stage}/traces/main-{m}.jsonl' for stage in ('exp4', 'rq1')
             for m in ('llada', 'dream')]
    paths += [f'results/stage3/traces/main-k{k}-{m}.jsonl' for k in (2, 3)
              for m in ('llada', 'dream')]
    paths += [f'results/bfcl/traces/test-orig-{m}.jsonl' for m in ('llada', 'dream')]
    paths += ['results/bfcl/scores/test-orig-dream.jsonl', 'results/phase1_5/pool-llada.json']
    result = {}
    for relative in paths:
        path = ROOT / relative
        info = dict(sha256=sha256(path))
        if path.suffix == '.jsonl':
            commits, dirty, n = set(), set(), 0
            for line in path.open():
                if not line.strip():
                    continue
                r = json.loads(line)
                n += 1
                if 'meta' in r:
                    commits.add(r['meta']['git_commit'])
                    dirty.add(r['meta']['git_dirty'])
            info.update(rows=n, generation_commits=sorted(commits),
                        generation_git_dirty=sorted(dirty))
        result[relative] = info
    return dict(checkout_commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                checkout_branch=subprocess.check_output(['git', 'branch', '--show-current'], cwd=ROOT, text=True).strip(),
                analysis_files_sha256={s: sha256(ROOT / s) for s in
                                       ('experiments/final_report.py', 'experiments/figures.py')},
                inputs=result)


def main():
    from experiments.figures import pf_df_gap, task_example

    task_example()
    pf_df_gap()
    exp4 = {m: load(f'results/exp4/traces/main-{m}.jsonl') for m in ('llada', 'dream')}
    scores = load('results/bfcl/scores/test-orig-dream.jsonl')
    result = dict(exp4_df_wrong_h_copy={m: h_copy(rs) for m, rs in exp4.items()},
                  llada_exp4_cf_position_all=position_effect(exp4['llada']),
                  llada_exp4_cf_position_excluding_b_ab=position_effect(exp4['llada'], exclude=True),
                  dream_bfcl_argument_errors={o: argument_errors(scores, o) for o in ('CF', 'L2R')},
                  bootstrap=dict(resamples=stats.B_DEFAULT, seed=stats.SEED_DEFAULT,
                                 interval='95% percentile', cluster='source (BFCL: item)'),
                  provenance=provenance())
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'diagnostics.json').write_text(json.dumps(result, indent=2) + '\n')
    h = result['exp4_df_wrong_h_copy']
    pos = result['llada_exp4_cf_position_excluding_b_ab']
    bfcl = result['dream_bfcl_argument_errors']
    ci = lambda v: f"{v['mean']:+.3f} [{v['lo']:+.3f}, {v['hi']:+.3f}]"
    inputs = result['provenance']['inputs']
    generation = '\n'.join(f"| `{stage}` | `{model}` | "
                           + ', '.join(f'`{c}`' for c in inputs[path]['generation_commits']) + ' |'
                           for stage, model, path in [
                               (f'{stage}/{trace}', m, f'results/{stage}/traces/{trace}-{m}.jsonl')
                               for stage, traces in [('rq1', ['main']), ('exp4', ['main']),
                                                     ('stage3', ['main-k2', 'main-k3']),
                                                     ('bfcl', ['test-orig'])]
                               for trace in traces for m in ('llada', 'dream')])
    text = f'''# Final-report figures and requested diagnostics

Computed from saved evaluation traces; no model generations were run. “Main” refers to
the synthetic evaluation split. BFCL uses `test-orig` and strict scores.

## (a) Target-row h copies among wrong two-hop DF answers

The denominator is all two-hop DF items with an incorrect **dependent** field.
The numerator is the subset whose dependent prediction, after the scoring convention's
whitespace stripping, equals the target row's `H`. The dependent can be `a` or `b`;
both directions and both layouts are included.

| Model | h copies / wrong dependent answers | Conditional share | All two-hop DF items |
|---|---:|---:|---:|
| LLaDA | {h['llada']['matches']}/{h['llada']['wrong_dependent']} | {100*h['llada']['share']:.2f}% | {h['llada']['total_two_hop_df']} |
| Dream | {h['dream']['matches']}/{h['dream']['wrong_dependent']} | {100*h['dream']['share']:.2f}% | {h['dream']['total_two_hop_df']} |

## (b) LLaDA Exp 4 CF position sensitivity

Remove every two-hop CF trace with direction `b` and output layout `ab`, regardless
of correctness. Retain **{pos['n_traces']} traces / {pos['n_fields']} field observations /
{pos['n_sources']} source clusters**. Positive effects mean the right field is committed later.

| Estimator | All four cells | Excluding direction-b × layout-ab |
|---|---:|---:|
| Original report's source-averaged right − left rank contrast | {ci(result['llada_exp4_cf_position_all']['raw_right_minus_left'])} | **{ci(pos['raw_right_minus_left'])}** |
| Position coefficient adjusted for dependency role and field identity | {ci(result['llada_exp4_cf_position_all']['role_field_adjusted'])} | **{ci(pos['role_field_adjusted'])}** |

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
| CF | {bfcl['CF']['errors']}/400 | {100*bfcl['CF']['rate']:.2f}% | [{100*bfcl['CF']['ci']['lo']:.2f}, {100*bfcl['CF']['ci']['hi']:.2f}]% |
| L2R | {bfcl['L2R']['errors']}/400 | {100*bfcl['L2R']['rate']:.2f}% | [{100*bfcl['L2R']['ci']['lo']:.2f}, {100*bfcl['L2R']['ci']['hi']:.2f}]% |

## (d) Source commits and reproducibility

Source checkout: **`{result['provenance']['checkout_commit']}`** on branch
**`{result['provenance']['checkout_branch']}`**. There is no local branch named `main`;
no branch switch was performed. The new plotting/diagnostic edits are local working-tree
changes, not part of that existing commit. Their SHA-256 hashes and all input file hashes
are recorded in [diagnostics.json](diagnostics.json).

Recorded generation commits (the datasets were generated at different commits):

| Stage / trace | Model | Generation commit |
|---|---|---|
{generation}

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
  `{{"a":"coins","b":"dump"}}`, and both values start masked. The shared masked scaffold
  is printed once beneath the pair; `[M]` denotes one masked token. The control diagram
  branches from the query key directly to the two answer fields.
- [PF−DF gap PDF](../figures/pf_df_gap.pdf): exactly **13.6 cm**, or **0.85\\textwidth**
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
\\begin{{figure}}[t]
  \\centering
  \\includegraphics[width=\\columnwidth]{{results/figures/task_example.pdf}}
  \\caption{{Matched two-hop and one-hop lookup tasks in V2 format. Only selected
  rows are shown. The two-hop path links the prerequisite to the dependent;
  the control makes both values directly available. Both fields start masked
  in the shared JSON scaffold, where [M] denotes one masked token.}}
  \\label{{fig:task}}
\\end{{figure}}

\\begin{{figure*}}[t]
  \\centering
  \\includegraphics[width=0.85\\textwidth]{{results/figures/pf_df_gap.pdf}}
  \\caption{{Prerequisite-first minus dependent-first accuracy on the dependent
  field, with 95\\% source-clustered bootstrap intervals. One-token values use
  LLaDA 128-row and Dream 16-row tables; two-/three-token values use LLaDA 64-row
  and Dream 16-row tables.}}
  \\label{{fig:pf-df-gap}}
\\end{{figure*}}
```
'''
    (OUT / 'report.md').write_text(text)
    print(json.dumps({k: v for k, v in result.items() if k != 'provenance'}, indent=2))
    print('wrote', OUT / 'report.md')


if __name__ == '__main__':
    main()
