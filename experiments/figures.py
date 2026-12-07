"""Figures for results/SUMMARY.md (PNG + PDF in results/figures/). Panels whose data are missing are skipped.

    python -m experiments.figures
"""
import json
from collections import defaultdict

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

from dlm import stats
from dlm.models import ROOT

OUT = ROOT / 'results/figures'
# Shared publication style: Times-compatible serif type and a restrained palette.
BLUE, ORANGE = '#365f7b', '#a45e47'
AQUA, YELLOW, MAGENTA = '#84a69a', '#d0b477', '#d9dfe4'
INK, INK2, GRID, SURFACE = '#202b33', '#5b6670', '#e5e9ec', '#ffffff'
ACL_FIGURE_WIDTH = 13.6 / 2.54  # 0.85 of ACL's 16 cm text width.
MODELS = (('llada', 'LLaDA-8B-Instruct'), ('dream', 'Dream-v0-Instruct-7B'))

# Match the actual embedded font in SAPER's paper bar charts and heatmap,
# rather than relying on its unavailable Times/Computer Modern fallbacks.
# References: protein_contrastive/bar_graphs/plot_all.py and
# protein_contrastive/film_analysis/analyze_film.py::plot_paper_figure.
SAPER_PAPER_STYLE = {
    'font.family': 'serif', 'font.serif': ['DejaVu Serif'], 'mathtext.fontset': 'cm',
    'font.size': 9, 'axes.labelsize': 10, 'axes.titlesize': 10,
    'xtick.labelsize': 8, 'ytick.labelsize': 8, 'legend.fontsize': 8,
    'text.color': 'black', 'axes.labelcolor': 'black',
    'xtick.color': 'black', 'ytick.color': 'black',
}

plt.rcParams.update({
    'font.family': 'STIXGeneral', 'font.size': 9, 'mathtext.fontset': 'stix',
    'text.color': INK, 'axes.edgecolor': INK2, 'axes.labelcolor': INK,
    'axes.labelsize': 9, 'axes.linewidth': .55,
    'xtick.color': INK2, 'ytick.color': INK2, 'xtick.labelsize': 9, 'ytick.labelsize': 9,
    'xtick.major.size': 2.5, 'ytick.major.size': 2.5,
    'xtick.major.width': .55, 'ytick.major.width': .55,
    'axes.spines.top': False, 'axes.spines.right': False,
    'figure.facecolor': SURFACE, 'axes.facecolor': SURFACE, 'savefig.facecolor': SURFACE,
    'axes.titlesize': 9, 'axes.titleweight': 'normal',
    'legend.frameon': False, 'legend.fontsize': 9,
    'legend.handlelength': 1.5, 'legend.handletextpad': .55,
    'legend.columnspacing': 1.8, 'pdf.fonttype': 42, 'ps.fonttype': 42,
    'lines.linewidth': 1, 'lines.markersize': 4.5,
})


def jsonl(path):
    return [json.loads(x) for x in open(path) if x.strip()] if path.exists() else []


def save(fig, name, exact_size=False):
    OUT.mkdir(parents=True, exist_ok=True)
    for ext in ('png', 'pdf'):
        with plt.rc_context({'pdf.fonttype': 42, 'savefig.facecolor': fig.get_facecolor()}):
            fig.savefig(OUT / f'{name}.{ext}', dpi=300, bbox_inches=None if exact_size else 'tight')
    plt.close(fig)
    print('wrote', OUT / f'{name}.png')


def grid(ax, axis='y'):
    ax.grid(axis=axis, color=GRID, linewidth=.45)
    ax.set_axisbelow(True)


def panel_label(ax, letter, text):
    """Compact panel identifiers; substantive explanations belong in captions."""
    ax.text(0, 1.06, f'({letter})  {text}', transform=ax.transAxes,
            ha='left', va='bottom', fontsize=9, color=INK)


def light_axes(ax):
    ax.spines['left'].set_visible(False)
    ax.spines['bottom'].set_color(GRID)
    ax.tick_params(axis='y', length=0, pad=4)


def rank_by_role_position():
    """Mean normalized CF commit rank by role x output position, two-hop items, per model and study."""
    studies = [('RQ1 study', ROOT / 'results/rq1/traces/main-{m}.jsonl'),
               ('Exp 4', ROOT / 'results/exp4/traces/main-{m}.jsonl')]
    data = [(t, m, label, [r for r in jsonl(ROOT / p.relative_to(ROOT).as_posix().format(m=m)) if r['order'] == 'CF' and r['hop'] == 2])
            for t, p in studies for m, label in MODELS]
    data = [d for d in data if d[3]]
    if not data:
        return
    titles = sorted({d[0] for d in data}, key=[s[0] for s in studies].index)
    fig, axes = plt.subplots(len(titles), 2, figsize=(ACL_FIGURE_WIDTH, 3.65),
                             squeeze=False, sharex=True, sharey=True)
    for t, m, label, rows in data:
        ax = axes[titles.index(t)][0 if m == 'llada' else 1]
        size = rows[0]['table_size']
        for role, color, marker, dx in (('prerequisite', BLUE, 'o', -.06), ('dependent', ORANGE, 's', .06)):
            ys, los, his = [], [], []
            for pos in ('left', 'right'):
                vals = [(r['ranks'][f], r['source_id']) for r in rows for f in ('A', 'B')
                        if r['roles'][f] == role and r['position'][f] == pos]
                c = stats.cluster_bootstrap([v for v, _ in vals], [s for _, s in vals])
                ys.append(c['mean']); los.append(c['mean'] - c['lo']); his.append(c['hi'] - c['mean'])
            xs = np.array([0, 1]) + dx
            ax.errorbar(xs, ys, yerr=[los, his], color=color, marker=marker, markersize=4.5,
                        linewidth=1, elinewidth=.8, capsize=2, capthick=.8,
                        markerfacecolor=color if role == 'prerequisite' else 'white',
                        markeredgecolor=color, markeredgewidth=.9, label=role.capitalize())
        ax.set_xticks([0, 1], ['Left field', 'Right field'])
        ax.set_xlim(-.25, 1.25)
        ax.set_ylim(-.035, 1.035)
        ax.set_yticks([0, .25, .5, .75, 1], ['0', '.25', '.50', '.75', '1'])
        letter = 'abcd'[titles.index(t) * 2 + (m == 'dream')]
        panel_label(ax, letter, f'{t} · {size} rows')
        grid(ax)
        light_axes(ax)
    fig.supylabel('Normalized commit rank (0 = first)', x=.025, fontsize=9)
    fig.text(.32, .97, 'LLaDA', ha='center', va='top', fontsize=10)
    fig.text(.78, .97, 'Dream', ha='center', va='top', fontsize=10)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc='lower center', ncol=2, bbox_to_anchor=(.56, .005))
    fig.subplots_adjust(left=.13, right=.98, top=.83, bottom=.16, hspace=.50, wspace=.27)
    save(fig, 'rank_role_position', exact_size=True)


@plt.rc_context(SAPER_PAPER_STYLE)
def pf_df_gap():
    """PF - DF dependent-field accuracy by hop: Exp 4 (1-token values) and Stage 3 (2- and 3-token values)."""
    conds = [('Exp 4', 'results/exp4/traces/main-{m}.jsonl', 1), ('Stage 3', 'results/stage3/traces/main-k2-{m}.jsonl', 2),
             ('Stage 3', 'results/stage3/traces/main-k3-{m}.jsonl', 3)]
    panels = []
    for m, label in MODELS:
        got = [(t, k, jsonl(ROOT / p.format(m=m))) for t, p, k in conds]
        got = [g for g in got if g[2]]
        if got:
            panels.append((label, got))
    if not panels:
        return
    # ACL: text width 16 cm; export at exactly 0.85 textwidth = 13.6 cm.
    # Fixed page size avoids bbox_inches='tight' silently changing the scale.
    height_inches = 2.4
    height_points = height_inches * 72
    fig, axes = plt.subplots(1, len(panels), figsize=(ACL_FIGURE_WIDTH, height_inches),
                             squeeze=False, sharex=True, sharey=True)
    fig.patch.set_facecolor('white')
    for ax, (label, got) in zip(axes[0], panels):
        ax.set_facecolor('white')
        ticks = []
        for i, (t, k, rs) in enumerate(got):
            dep = defaultdict(dict)
            for r in rs:
                if r['order'] in ('PF', 'DF'):
                    dep[r['order']][(r['source_id'], r['direction'], r['layout'], r['hop'])] = float(r['dependent_correct'])
            for hop, color, marker, dx in ((2, BLUE, 'o', -.16), (1, ORANGE, 's', .16)):
                keys = sorted(x for x in dep['PF'] if x[3] == hop and x in dep['DF'])
                c = stats.paired_bootstrap([dep['PF'][x] for x in keys], [dep['DF'][x] for x in keys], [x[0] for x in keys])
                ax.errorbar([i + dx], [100 * c['mean']], yerr=[[100 * (c['mean'] - c['lo'])], [100 * (c['hi'] - c['mean'])]],
                            color=color, marker=marker, markersize=4, linewidth=.8, elinewidth=.8,
                            capsize=2, capthick=.8, markeredgecolor=color,
                            markerfacecolor=color if hop == 2 else 'white', markeredgewidth=1,
                            label=('two-hop' if hop == 2 else 'one-hop control') if i == 0 else None)
            tick = '1 token' if k == 1 else f'{k} tokens'
            ticks.append((i, tick))
        ax.axhline(0, color=INK2, linewidth=.7)
        ax.set_xticks([t for t, _ in ticks], [l for _, l in ticks], fontsize=8)
        ax.tick_params(axis='y', labelsize=8)
        ax.set_yticks([0, 20, 40, 60])
        ax.set_xlim(-.5, len(got) - .5)
        ax.set_ylim(-7, 68)
        # Model identifiers only: no figure or axes titles.
        ax.text(.5, 1.035, '(a) LLaDA' if label.startswith('LLaDA') else '(b) Dream',
                transform=ax.transAxes, ha='center', va='bottom', fontsize=10)
        grid(ax)
        light_axes(ax)
        ax.spines['bottom'].set_visible(False)
    fig.supylabel('PF − DF accuracy (pp)', x=.015, y=.5 + 2 / height_points, fontsize=10)
    handles, labels = axes[0][0].get_legend_handles_labels()
    fig.legend(handles, labels, loc='upper center', ncol=2, fontsize=8,
               bbox_to_anchor=(.55, 1.0), borderaxespad=.2, handlelength=1.2,
               columnspacing=1.4)
    fig.text(.55, 4 / height_points, '1 token: LLaDA 128 rows / Dream 16 rows',
             ha='center', va='bottom', fontsize=8, color=INK2)
    # Keep header/footer padding fixed: the extra height belongs to the data panels.
    fig.subplots_adjust(left=.105, right=.985, top=1 - 30 / height_points,
                        bottom=34 / height_points, wspace=.10)
    save(fig, 'pf_df_gap', exact_size=True)


@plt.rc_context(SAPER_PAPER_STYLE)
def task_example():
    """Matched V2 two-/one-hop items from real Exp 4 LLaDA source 23.

    Export exactly one ACL column (7.7 cm). Only one row of each 128-row
    table is shown. The one-hop mapping is inert filler from the same source.
    """
    from matplotlib.offsetbox import AnchoredOffsetbox, HPacker, TextArea, VPacker
    import re
    from tasks import lookup

    rows = jsonl(ROOT / 'results/exp4/traces/main-llada.jsonl')
    selected = {r['hop']: r for r in rows if r['source_id'] == 23 and r['direction'] == 'a'
                and r['layout'] == 'ab' and r['order'] == 'CF'}
    if set(selected) != {1, 2}:
        raise ValueError('missing matched Exp 4 example')
    row = selected[2]
    words = json.loads((ROOT / 'results/phase1_5/pool-llada.json').read_text())
    source = lookup.make_source(row['table_size'], row['source_id'], words, row['meta']['seed'])
    t = source['rows'][source['target']]
    assert t == selected[1]['target'] == row['target']
    # The strings below are literal V2 rows, wrapped after the second column.
    pair = {}
    for hop in (2, 1):
        lines = lookup.rl_tables(source, 'a', hop).splitlines()
        anchor = next(s for s in lines if s.startswith(f"key={t['q']} |"))
        mapping = f"a={t['A']} | b={t['B']}" if hop == 2 else f"d={t['D']} | e={t['E']}"
        assert mapping in lines
        pair[hop] = (anchor.replace(' | h=', '\n| h='), mapping)

    # Work in physical PDF points so that tightening whitespace never shrinks type.
    fig = plt.figure(figsize=(7.7 / 2.54, 1.95))
    ax = fig.add_axes([0, 0, 1, 1])
    width, height = fig.get_size_inches() * 72
    ax.set(xlim=(0, width), ylim=(0, height))
    ax.axis('off')
    fig.patch.set_facecolor('white')

    def code(x, y, content, mono=False):
        lines = []
        for line in content.splitlines():
            parts = re.split(r'(a=\w+|b=\w+|"a"|"b")', line)
            pieces = [TextArea(part, textprops=dict(
                family='DejaVu Sans Mono' if mono else 'DejaVu Serif', fontsize=8,
                color=BLUE if part.startswith('a=') or part == '"a"' else
                ORANGE if part.startswith('b=') or part == '"b"' else INK))
                for part in parts if part]
            lines.append(HPacker(children=pieces, align='baseline', pad=0, sep=0))
        block = VPacker(children=lines, align='left', pad=0, sep=1.5)
        ax.add_artist(AnchoredOffsetbox(loc='upper left', child=block, frameon=False,
                                       pad=0, borderpad=0, bbox_to_anchor=(x, y),
                                       bbox_transform=ax.transData))

    ax.text(width / 2, height - 4, f"Query key: {t['q']}", ha='center', va='top', fontsize=8)
    for x, hop in ((8, 2), (118, 1)):
        ax.text(x, 123, '(a) Two-hop' if hop == 2 else '(b) One-hop control',
                ha='left', va='top', fontsize=8.5)
        ax.plot([x, x + 92], [111, 111], color=INK, linewidth=.55)
        ax.text(x, 106, 'Anchor row', va='top', fontsize=8, color=INK2)
        code(x, 95, pair[hop][0])
        ax.text(x, 73, 'Mapping row' if hop == 2 else 'Mapping row (filler)',
                va='top', fontsize=8, color=INK2)
        code(x, 62, pair[hop][1])
        if hop == 2:
            ax.text(x + 20, 46, t['A'], fontsize=8, ha='center', va='top', color=BLUE)
            ax.text(x + 72, 46, t['B'], fontsize=8, ha='center', va='top', color=ORANGE)
            ax.annotate('', (x + 55, 42), (x + 38, 42),
                        arrowprops=dict(arrowstyle='->', color=INK2, lw=.8))
            ax.text(x + 20, 35, 'prerequisite', fontsize=8, ha='center', va='top', color=BLUE)
            ax.text(x + 72, 35, 'dependent', fontsize=8, ha='center', va='top', color=ORANGE)
        else:
            ax.text(x + 8, 41, t['q'], fontsize=8, va='center')
            ax.text(x + 54, 47, f"a={t['A']}", fontsize=8, va='center', color=BLUE)
            ax.text(x + 54, 33, f"b={t['B']}", fontsize=8, va='center', color=ORANGE)
            for y in (47, 33):
                ax.annotate('', (x + 50, y), (x + 25, 41),
                            arrowprops=dict(arrowstyle='->', color=INK2, lw=.7))
    ax.plot([8, width - 8], [23, 23], color=GRID, linewidth=.6)
    ax.text(8, 17, 'Masked JSON\n(both tasks)', fontsize=8, va='top', color=INK2, linespacing=1.05)
    code(80, 15, '{"a":"[M]","b":"[M]"}', mono=True)
    save(fig, 'task_example', exact_size=True)


def bfcl_errors():
    classes = (('correct', 'AST correct', BLUE), ('argument_error', 'Argument error', '#c98c73'),
               ('wrong_function', 'Wrong function', AQUA), ('wrong_count', 'Wrong call count', YELLOW),
               ('parse_error', 'Parse error', MAGENTA))
    panels = []
    for m, label in MODELS:
        rows = []
        for t in ('test-orig', 'test-rev'):
            sc = ROOT / f'results/bfcl/scores/{t}-{m}.jsonl'
            rows += jsonl(sc)
        if rows:
            panels.append((label, rows))
    if not panels:
        return
    groups = ('L2R', 'R2L', 'random', 'CF')
    fig, axes = plt.subplots(2, len(panels), figsize=(ACL_FIGURE_WIDTH, 3.85),
                             squeeze=False, sharex=True, sharey=True)
    for col, (label, rows) in enumerate(panels):
        for row, schema in enumerate(('original', 'reversed')):
            ax = axes[row, col]
            bars = []
            for g in groups:
                sub = [r for r in rows if r['schema'] == schema and (r['order'] == g or (g == 'random' and r['order'].startswith('random')))]
                if sub:
                    bars.append((g, {c: 100 * np.mean([r['error_class'] == c for r in sub]) for c, _, _ in classes}))
            y = np.arange(len(bars))
            left = np.zeros(len(bars))
            for c, name, color in classes:
                v = np.array([b[1][c] for b in bars])
                ax.barh(y, v, left=left, color=color, height=.64,
                        edgecolor=SURFACE, linewidth=.55, label=name)
                for yi, (vi, li) in enumerate(zip(v, left)):
                    if vi >= 18:
                        ax.text(li + vi / 2, yi, f'{vi:.1f}'.rstrip('0').rstrip('.'),
                                ha='center', va='center', fontsize=8,
                                color='white' if c == 'correct' else INK)
                left += v
            ax.set_yticks(y, [b[0] for b in bars])
            ax.set_ylim(3.65, -.65)
            ax.set_xlim(0, 100)
            ax.set_xticks([0, 25, 50, 75, 100])
            ax.tick_params(axis='y', labelleft=True)
            panel_label(ax, 'abcd'[row * len(panels) + col], f'{schema.capitalize()} schema')
            grid(ax, 'x')
            light_axes(ax)
    handles, labels = axes[0][0].get_legend_handles_labels()
    fig.text(.31, .97, 'LLaDA', ha='center', va='top', fontsize=10)
    fig.text(.79, .97, 'Dream', ha='center', va='top', fontsize=10)
    fig.supxlabel('Share of outputs (%)', x=.55, y=.16, fontsize=9)
    fig.legend(handles, labels, loc='lower center', ncol=3,
               bbox_to_anchor=(.52, .005), fontsize=8.5, columnspacing=1.25, handlelength=1.3)
    fig.subplots_adjust(left=.11, right=.965, top=.83, bottom=.26, hspace=.52, wspace=.40)
    save(fig, 'bfcl_errors', exact_size=True)


def bfcl_commit_heatmap():
    """Mean normalized commit step for each canvas position, by order (BFCL, original schema)."""
    panels = []
    for m, label in MODELS:
        p = ROOT / f'results/bfcl/traces/test-orig-{m}.jsonl'
        if not p.exists():
            continue
        acc = defaultdict(lambda: np.zeros(64))
        cnt = defaultdict(int)
        for x in open(p):
            r = json.loads(x)
            g = 'random' if r['order'].startswith('random') else r['order']
            L = r['length']
            start = min(s['pos'] for s in r['steps'])
            v = np.zeros(L)
            for s in r['steps']:
                v[s['pos'] - start] = s['step'] / (L - 1)
            acc[g] += v
            cnt[g] += 1
        panels.append((label, {g: acc[g] / cnt[g] for g in acc}))
    if not panels:
        return
    groups = ('L2R', 'R2L', 'random', 'CF')
    from matplotlib.colors import LinearSegmentedColormap
    cmap = LinearSegmentedColormap.from_list('commit_step',
                                             ['#f3f6f7', '#cfdee4', '#94b3c2', '#567d98', '#263f59'])
    fig, axes = plt.subplots(len(panels), 1, figsize=(ACL_FIGURE_WIDTH, 2.85), squeeze=False)
    for row, (ax, (label, d)) in enumerate(zip(axes[:, 0], panels)):
        gs = [g for g in groups if g in d]
        im = ax.imshow(np.vstack([d[g] for g in gs]), aspect='auto', cmap=cmap,
                       vmin=0, vmax=1, interpolation='nearest')
        ax.set_yticks(range(len(gs)), gs)
        ax.set_xticks([0, 16, 32, 48, 63])
        ax.tick_params(axis='y', length=0)
        for boundary in np.arange(.5, len(gs) - .5):
            ax.axhline(boundary, color='white', linewidth=.65)
        panel_label(ax, 'ab'[row], 'LLaDA' if label.startswith('LLaDA') else 'Dream')
        for s in ax.spines.values():
            s.set_visible(False)
    axes[0, 0].tick_params(axis='x', labelbottom=False)
    cax = fig.add_axes([.89, .22, .018, .64])
    cb = fig.colorbar(im, cax=cax, ticks=[0, .5, 1])
    cb.outline.set_visible(False)
    cb.ax.tick_params(length=2, width=.5)
    cb.set_label('Commit step (0 = first, 1 = last)', fontsize=9, labelpad=5)
    fig.supxlabel('Canvas position', x=.49, y=.045, fontsize=9)
    fig.subplots_adjust(left=.13, right=.855, top=.88, bottom=.18, hspace=.46)
    save(fig, 'bfcl_commit_heatmap', exact_size=True)


def main():
    task_example()
    rank_by_role_position()
    pf_df_gap()
    bfcl_errors()
    bfcl_commit_heatmap()


if __name__ == '__main__':
    main()
