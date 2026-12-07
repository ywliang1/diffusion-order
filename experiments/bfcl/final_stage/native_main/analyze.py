"""Frozen complete-grid paired analysis, never interim held-out inference."""
from collections import Counter
import json

import numpy as np

from .common import CATEGORIES, MODELS, OUT, SHARDS, arms, rows, save, sha
from .prepare import CONFIG, verify
from .stats import bootstrap_means, estimate, exact_paired_p


def outcome_vectors(scores, items):
    ids = sorted(items)
    expected = {(m, i, f, p) for m in MODELS for i in ids for f, p in arms(m)}
    by = {(r['model'], r['item_id'], r['format'], r['policy']): r for r in scores}
    if len(scores) != len(by) or set(by) != expected:
        raise RuntimeError('Analysis requires the exact complete native main grid')
    for r in scores:
        item = items[r['item_id']]
        if (r['category'], r['source_group']) != (item['category'], item['source_group']):
            raise RuntimeError('Score source identity differs from frozen question')
    if len({items[i]['source_group'] for i in ids}) != len(ids):
        raise RuntimeError('Expected one held-out question per source group')
    vectors, descriptors = {}, {}
    for model in MODELS:
        for fmt, policy in arms(model):
            for metric in (('correct', 'official_pipeline_correct') if fmt == 'json' else ('correct',)):
                key = f'{model}/{fmt}/{policy}/{metric}'
                vectors[key] = np.array([by[model, i, fmt, policy][metric] for i in ids], dtype=float)
                descriptors[key] = dict(model=model, format=fmt, policy=policy, metric=metric, kind='accuracy', primary=False)
    for model in ('llada', 'dream'):
        for first, second in [('CF', 'L2R'), ('NPF', 'CF'), ('NPF', 'L2R')]:
            key = f'{model}/python/{first}-{second}'
            a, b = [vectors[f'{model}/python/{p}/correct'] for p in (first, second)]
            vectors[key] = a-b
            wins, losses = int(np.sum(a>b)), int(np.sum(a<b))
            p = exact_paired_p(wins, losses)
            descriptors[key] = dict(model=model, format='python', comparison=f'{first}-{second}',
                kind='contrast', metric='correct', primary=True, wins=wins, losses=losses,
                exact_paired_p=p, p_bonferroni=min(1., CONFIG['primary_family_size']*p),
                reject_familywise_05=CONFIG['primary_family_size']*p <= .05)
        for metric in ('correct', 'official_pipeline_correct'):
            key = f'{model}/json/CF-L2R/{metric}'
            vectors[key] = vectors[f'{model}/json/CF/{metric}']-vectors[f'{model}/json/L2R/{metric}']
            descriptors[key] = dict(model=model, format='json', comparison='CF-L2R', metric=metric, kind='contrast', primary=False)
            for policy in ('CF', 'L2R'):
                key = f'{model}/format/json-python/{policy}/{metric}'
                vectors[key] = vectors[f'{model}/json/{policy}/{metric}']-vectors[f'{model}/python/{policy}/correct']
                descriptors[key] = dict(model=model, policy=policy, comparison='json-python', metric=metric,
                    kind='format_contrast', primary=False)
    return ids, vectors, descriptors


def analyze():
    from .run import validate_trace, stem
    frozen = verify()
    found, trace_hashes, workers = [], {}, []
    for model in MODELS:
        found.extend(validate_trace('test', model, require_complete=True))
        for shard in range(SHARDS[model]):
            label = stem('test', model, shard)
            for suffix in ('.jsonl', '.state.json'):
                q = OUT/'traces'/f'{label}{suffix}'
                trace_hashes[str(q.relative_to(OUT))] = sha(q)
            workers.append(json.loads((OUT/'traces'/f'{label}.state.json').read_text()))
    scores = rows(OUT/'main_scores.jsonl')
    if len(found) != len(scores) or {r['run_id'] for r in found} != {r['run_id'] for r in scores}:
        raise RuntimeError('Scores do not cover all native main traces exactly')
    quality = json.loads((OUT/'main_quality_notes.json').read_text())
    assert quality['scores_sha256'] == sha(OUT/'main_scores.jsonl')
    items = {r['id']: r for r in rows(OUT/'test.jsonl')}
    assert len(items) == 200 and Counter(r['category'] for r in items.values()) == CONFIG['category_counts']
    ids, vectors, descriptors = outcome_vectors(scores, items)
    keys = list(vectors)
    center, boot = bootstrap_means(np.column_stack([vectors[k] for k in keys]),
        [items[i]['category'] for i in ids], CONFIG['bootstrap_replicates'], CONFIG['bootstrap_seed'])
    estimates = {k: dict(**descriptors[k], **estimate(center[j], boot[:, j], descriptors[k]['primary'],
        CONFIG['primary_family_size'])) for j, k in enumerate(keys)}
    cells = []
    for model in MODELS:
        for fmt, policy in arms(model):
            for category in (None, *CATEGORIES):
                sub = [r for r in scores if (r['model'], r['format'], r['policy']) == (model, fmt, policy)
                       and (category is None or r['category'] == category)]
                cells.append(dict(model=model, format=fmt, policy=policy, category=category or 'all',
                    count=len(sub), correct=sum(r['correct'] for r in sub),
                    official_pipeline_correct=sum(r['official_pipeline_correct'] for r in sub),
                    parse_valid=sum(r['parse_valid'] for r in sub), error_counts=dict(Counter(r['error_class'] for r in sub)),
                    error_rates={k: sum(r['error_class'] == k for r in sub)/len(sub)
                        for k in ('parse_error', 'wrong_function', 'wrong_call_count', 'argument_error')},
                    error_rate_denominator=len(sub), eos_found=sum(r['eos_found'] for r in sub),
                    median_visible_tokens=float(np.median([r['eos_position'] for r in sub])),
                    max_visible_tokens=max(r['eos_position'] for r in sub),
                    near_canvas_boundary_ge_368=sum(r['eos_position'] >= 368 for r in sub),
                    npf_transitions=sum(bool(r['prefix_transition']) for r in sub),
                    npf_fallbacks=sum(not r['prefix_transition'] for r in sub) if policy == 'NPF' else None,
                    npf_argument_spill=sum(bool(r['prefix_transition'] and r['prefix_transition']['argument_spill_characters']) for r in sub),
                    mean_seconds=float(np.mean([r['seconds'] for r in sub]))))
    result = dict(scope=frozen['scope'], freeze_sha256=sha(OUT/'freeze.json'),
        source_base_commit=frozen['source_base_commit'], scores_sha256=sha(OUT/'main_scores.jsonl'),
        trace_sha256=trace_hashes, workers=workers, config=CONFIG, numpy_version=np.__version__,
        estimates=estimates, cells=cells, quality=quality,
        interpretation='Primary family: six Python comparisons; exact paired tests use Bonferroni, bootstrap intervals are percentile estimates. Secondary results are exploratory.',
        units='Accuracies and contrasts are proportions; multiply by 100 for percent / percentage points.')
    save('main_summary.json', result)
    report = '# Native BFCL held-out single-turn results\n\n'
    report += 'All 2,400 completions on 200 original BFCL questions are complete and scored. '
    report += 'All policies generate the whole response. This is a source-grouped subset, not the full leaderboard or a dependent tool-chain evaluation.\n\n'
    report += '| Model | Python CF | Python L2R | Python NPF |\n|---|---:|---:|---:|\n'
    for model in MODELS:
        values = [f'{100*estimates[f"{model}/python/{p}/correct"]["estimate"]:.1f}%' for p in (['AR'] if model == 'qwen' else ['CF', 'L2R', 'NPF'])]
        report += f'| {model} | ' + ('— | '+values[0]+' (AR) | —' if model == 'qwen' else ' | '.join(values))+' |\n'
    report += '\n## Primary paired comparisons\n\nAll effects are first policy minus second in percentage points. '
    report += 'The bootstrap resamples whole source groups within category strata, retaining the fixed 50/50/100 mixture. '
    report += 'The exact paired tests and adjusted intervals account for six primary comparisons.\n\n'
    report += '| Comparison | Difference (pp) | 95% CI | Adjusted 99.1667% CI | Adjusted exact p |\n|---|---:|---|---|---:|\n'
    for key, r in estimates.items():
        if not r['primary']: continue
        ci = lambda v: '['+', '.join(f'{100*x:.2f}' for x in v)+']'
        report += f'| {key} | {100*r["estimate"]:.2f} | {ci(r["ci95"])} | {ci(r["ci_bonferroni"])} | {r["p_bonferroni"]:.4g} |\n'
    report += '\nThe exact paired test defines the preregistered familywise decision; bootstrap intervals are approximate. '
    report += 'An inconclusive comparison is not evidence of equivalence.\n\n'
    report += '## JSON accuracy\n\n| Model | Policy | Strict JSON + official AST | Unmodified official JSON pipeline |\n|---|---|---:|---:|\n'
    for cell in cells:
        if cell['category'] != 'all' or cell['format'] != 'json': continue
        report += f'| {cell["model"]} | {cell["policy"]} | {100*cell["correct"]/cell["count"]:.1f}% | {100*cell["official_pipeline_correct"]/cell["count"]:.1f}% |\n'
    report += '\nBoth JSON pipelines were frozen before test generation because the pinned official parser mishandles nested data. '
    report += 'Python uses the original official parser and checker. The JSON parser routes have different tolerances; their difference is not solely semantic reasoning.\n\n'
    report += '## Errors and limitations\n\n| Model | Format | Policy | Parse error | Wrong function | Wrong count | Argument error | No EOS |\n|---|---|---|---:|---:|---:|---:|---:|\n'
    for c in cells:
        if c['category'] != 'all': continue
        values = [c['error_counts'].get(k, 0) for k in ('parse_error', 'wrong_function', 'wrong_call_count', 'argument_error')]
        report += f'| {c["model"]} | {c["format"]} | {c["policy"]} | '+' | '.join(str(x) for x in values+[c['count']-c['eos_found']])+' |\n'
    report += '\nEvery error count above has denominator 200, including formatting failures and retained annotation defects. '
    report += 'JSON error classes use the strict JSON reader; its original-pipeline correctness is reported separately. '
    report += 'Checker error labels have precedence and can obscure additional mistakes. '
    report += 'EOS and near-boundary counts, NPF switches/fallbacks/spill, runtime and per-category results are in [main_summary.json](main_summary.json). '
    report += 'A near-boundary flag does not by itself establish truncation. Outputs are neither repaired nor reduced to their first call. '
    report += 'NPF can commit initial argument characters in the token containing the opening parenthesis. '
    report += 'Any native annotation defects found after completion remain in the official denominator and are listed in [main_quality_notes.json](main_quality_notes.json). '
    report += 'These data do not isolate the synthetic prerequisite/dependent mechanism or evaluate stateful tool chains.\n\n'
    report += f'Source base commit: `{frozen["source_base_commit"]}`; the uncommitted source is identified by freeze SHA256 `{sha(OUT/"freeze.json")}`. '
    report += 'See the summary for all code/data and trace provenance.\n'
    path = OUT/'report.md'
    if path.exists() and path.read_text() != report: raise RuntimeError('Existing native main report differs')
    path.write_text(report)
    print('Saved native main summary and report:', path)


if __name__ == '__main__':
    analyze()
