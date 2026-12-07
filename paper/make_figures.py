"""Figures for the native BFCL study in the course paper.

Reads the saved CSV tables and the per-arm interval table in the final-report
bundle; launches no model runs.

    MPLCONFIGDIR=/data/scratch/linrui/llada_home/.mpl .venv/bin/python paper/make_figures.py
"""
import csv
import re
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / 'results/final_report/tables'
DETAILS = ROOT / 'results/final_report/bfcl_details.md'
OUT = Path(__file__).resolve().parent / 'figures'

# Categorical slots 1-4 of the validated reference palette (all checks pass in
# light mode; low surface contrast is relieved by value labels and marker shapes).
POLICY = {'CF': ('#257de0', 'o'), 'L2R': ('#f47230', 's'), 'NPF': ('#00b894', '^')}
ERRORS = (('parse_error', 'Parse error', '#257de0'),
          ('wrong_function', 'Wrong function', '#f47230'),
          ('wrong_call_count', 'Wrong call count', '#00b894'),
          ('argument_error', 'Argument error', '#f2a600'))
INK, INK2, GRID = '#202b33', '#5b6670', '#e5e9ec'
MODEL = {'llada': 'LLaDA', 'dream': 'Dream', 'qwen': 'Qwen (AR)'}

plt.rcParams.update({
    'font.family': 'STIXGeneral', 'mathtext.fontset': 'stix', 'font.size': 8,
    'text.color': INK, 'axes.edgecolor': INK2, 'axes.labelcolor': INK,
    'axes.labelsize': 8, 'axes.linewidth': .55, 'axes.titlesize': 8.5,
    'xtick.color': INK2, 'ytick.color': INK, 'xtick.labelsize': 8, 'ytick.labelsize': 8,
    'xtick.major.size': 2.5, 'ytick.major.size': 0, 'xtick.major.width': .55,
    'axes.spines.top': False, 'axes.spines.right': False, 'axes.spines.left': False,
    'legend.frameon': False, 'legend.fontsize': 7.5, 'pdf.fonttype': 42, 'ps.fonttype': 42,
})


def rows(name):
    with open(TABLES / name) as f:
        return list(csv.DictReader(f))


def arm_intervals():
    """Per-arm 95% intervals for Python accuracy, from the bundle's table 8.3."""
    out = {}
    pat = re.compile(r'^\| (\w+) \| python \| (\w+) \| official Python \| ([\d.]+) \[([\d.]+), ([\d.]+)\] \|$')
    for line in DETAILS.read_text().splitlines():
        m = pat.match(line)
        if m:
            out[(m[1], m[2])] = tuple(float(m[i]) for i in (3, 4, 5))
    assert len(out) == 7, out
    return out


def native_figure():
    acc = arm_intervals()
    prim = rows('native_primary.csv')
    fig, (a, b) = plt.subplots(1, 2, figsize=(13.6 / 2.54, 5.0 / 2.54),
                               gridspec_kw={'wspace': .55, 'width_ratios': [1, 1.05]})

    # (a) accuracy by policy, one row per model x policy.
    labels, y = [], 0
    ys = {}
    for model in ('llada', 'dream'):
        for pol in ('CF', 'L2R', 'NPF'):
            ys[(model, pol)] = y
            labels.append(f'{MODEL[model]} {pol}')
            y -= 1
        y -= .6
    for (model, pol), yy in ys.items():
        est, lo, hi = acc[(model, pol)]
        color, marker = POLICY[pol]
        a.plot([lo, hi], [yy, yy], color=color, lw=1.1, solid_capstyle='butt', zorder=2)
        a.plot(est, yy, marker=marker, ms=5, color=color, mec='white', mew=.8, zorder=3)
        a.text(lo - 2, yy, f'{est:.1f}', va='center', ha='right', fontsize=7, color=INK)
    q = acc[('qwen', 'AR')][0]
    a.axvline(q, color=INK2, lw=.7, ls=(0, (3, 2)), zorder=1)
    a.text(q + 1.5, 1.05, f'Qwen AR\n{q:.1f}', ha='left', va='center', fontsize=7, color=INK2, linespacing=.9)
    a.set_yticks(list(ys.values()), labels)
    a.set_xlim(20, 100)
    a.set_ylim(min(ys.values()) - .7, 1.4)
    a.set_xlabel('Python accuracy (%), 95% CI')
    a.grid(axis='x', color=GRID, lw=.5)
    a.set_axisbelow(True)
    a.set_title('(a) Accuracy by order', loc='left')

    # (b) the six preregistered paired contrasts with Bonferroni-adjusted intervals.
    order = [('llada', 'CF-L2R'), ('llada', 'NPF-CF'), ('llada', 'NPF-L2R'),
             ('dream', 'CF-L2R'), ('dream', 'NPF-CF'), ('dream', 'NPF-L2R')]
    by = {(r['model'], r['comparison']): r for r in prim}
    yb, ticks, y = [], [], 0
    for i, key in enumerate(order):
        if i == 3:
            y -= .6
        r = by[key]
        d, lo, hi = float(r['difference_pp']), float(r['adjusted_lo_pp']), float(r['adjusted_hi_pp'])
        rej = r['reject'] == 'True'
        b.plot([lo, hi], [y, y], color=INK, lw=1.1, solid_capstyle='butt', zorder=2)
        b.plot(d, y, 'o', ms=5, color=INK if rej else 'white', mec=INK, mew=1, zorder=3)
        b.text(hi + 2, y, f'{d:+.1f}'.replace('-', '\u2212'), va='center', ha='left', fontsize=7)
        yb.append(y)
        ticks.append(f"{MODEL[key[0]]} {key[1].replace('-', ' $-$ ')}")
        y -= 1
    b.axvline(0, color=INK2, lw=.7, zorder=1)
    b.set_yticks(yb, ticks)
    b.set_xlim(-45, 45)
    b.set_ylim(min(yb) - .7, .7)
    b.set_xlabel('Paired difference (points), adjusted CI')
    b.grid(axis='x', color=GRID, lw=.5)
    b.set_axisbelow(True)
    b.set_title('(b) Preregistered contrasts', loc='left')
    b.legend(handles=[Line2D([], [], marker='o', ls='', color=INK, ms=5, label='rejects'),
                      Line2D([], [], marker='o', ls='', mfc='white', mec=INK, ms=5, label='does not reject')],
             loc='upper left', bbox_to_anchor=(-.02, 1.02), handletextpad=.2, borderaxespad=0)
    save(fig, 'native_bfcl')


def error_figure():
    err = [r for r in rows('native_errors.csv') if r['format'] == 'python']
    arms = [('llada', 'CF'), ('llada', 'L2R'), ('llada', 'NPF'),
            ('dream', 'CF'), ('dream', 'L2R'), ('dream', 'NPF'), ('qwen', 'AR')]
    by = {(r['model'], r['policy']): r for r in err}
    fig, ax = plt.subplots(figsize=(7.7 / 2.54, 5.4 / 2.54))
    y, ys = 0, []
    for i, arm in enumerate(arms):
        if i in (3, 6):
            y -= .45
        r = by[arm]
        left = 0
        for key, _, color in ERRORS:
            n = int(r[key])
            if n:
                ax.barh(y, n, left=left, height=.68, color=color, edgecolor='white', linewidth=1)
                if n >= 9:
                    ax.text(left + n / 2, y, str(n), ha='center', va='center', fontsize=6.5, color=INK)
            left += n
        ax.text(left + 2, y, f'{left}', va='center', ha='left', fontsize=7, color=INK2)
        ys.append(y)
        y -= 1
    ax.set_yticks(ys, [f'{MODEL[m]} {p}' if m != 'qwen' else MODEL[m] for m, p in arms])
    ax.set_ylim(min(ys) - .5, max(ys) + .5)  # LLaDA CF at the top
    ax.set_xlim(0, 135)
    ax.set_xlabel('Wrong responses out of 200 (Python)')
    ax.grid(axis='x', color=GRID, lw=.5)
    ax.set_axisbelow(True)
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=c, label=l) for _, l, c in ERRORS],
              loc='lower center', bbox_to_anchor=(.42, 1.0), ncol=2, handlelength=1, columnspacing=1)
    save(fig, 'native_errors')


def save(fig, name):
    OUT.mkdir(exist_ok=True)
    for ext in ('pdf', 'png'):
        fig.savefig(OUT / f'{name}.{ext}', bbox_inches='tight', pad_inches=.02, dpi=300)
    plt.close(fig)


if __name__ == '__main__':
    native_figure()
    error_figure()
