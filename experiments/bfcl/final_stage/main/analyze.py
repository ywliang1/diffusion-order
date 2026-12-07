"""Complete-grid official scoring and preregistered paired source analysis."""
import argparse
import ast
from collections import defaultdict
from importlib import metadata
import json
import math

import numpy as np

from .prepare import CONFIG, OUT, SOURCE_COUNT, EXPECTED_DECODES, data_path, rows, sha
from .run import records, verify, SHARDS_PER_MODEL, trace_stem, source_shard
from .stats import bootstrap_means, interval


def source_statistics(by_model, sources):
    """Reduce the four layouts to one vector per independent source."""
    arms = defaultdict(list)
    for model, found in by_model.items():
        for r in found:
            arms[model, r['source_id'], r['hop'], r['order']].append(r)
    vectors, descriptors = {}, {}
    for model in CONFIG['models']:
        for metric in ('dependent_correct', 'full_call_correct'):
            prefix = f'{model}/{metric}'
            for hop in (1, 2):
                for order in CONFIG['schedules']:
                    key = f'{prefix}/h{hop}/{order}'
                    values = []
                    for s in sources:
                        cell = arms[model, s['source_id'], hop, order]
                        layouts = {(r['input_layout'], r['output_layout']) for r in cell}
                        assert len(cell) == len(layouts) == 4, (model, s['source_id'], hop, order)
                        values.append(sum(r[metric] for r in cell) / 4)
                    vectors[key] = np.asarray(values)
                    descriptors[key] = dict(model=model, metric=metric, kind='arm', hop=hop, order=order, primary=False)
                for name, left, right in (('gap', 'PF', 'DF'), ('cf_minus_df', 'CF', 'DF'), ('pf_minus_cf', 'PF', 'CF')):
                    key = f'{prefix}/{name}_h{hop}'
                    vectors[key] = vectors[f'{prefix}/h{hop}/{left}'] - vectors[f'{prefix}/h{hop}/{right}']
                    descriptors[key] = dict(model=model, metric=metric, kind='contrast', hop=hop,
                                            contrast=f'{left}-{right}', primary=False)
            key = f'{prefix}/interaction'
            vectors[key] = vectors[f'{prefix}/gap_h2'] - vectors[f'{prefix}/gap_h1']
            descriptors[key] = dict(model=model, metric=metric, kind='contrast', contrast='gap_h2-gap_h1',
                                    primary=metric == 'dependent_correct')
    return vectors, descriptors


def parsed_price(value):
    try:
        v = ast.literal_eval(value.strip())
    except (SyntaxError, ValueError):
        return None
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None


def error_summary(found, sources):
    by_source = {s['source_id']: s for s in sources}
    wrong = [r for r in found if r['hop'] == 2 and r['order'] == 'DF' and not r['dependent_correct']]
    historical, nonnumeric = 0, 0
    for r in wrong:
        s = by_source[r['source_id']]
        h = s['state']['orders'][str(s['target_order_id'])]['price']
        value = parsed_price(r['predicted']['price'])
        nonnumeric += value is None
        historical += value is not None and abs(value - h) < 1e-8
    cf_patterns = {}
    for hop in (1, 2):
        counts = defaultdict(int)
        for r in found:
            if r['order'] != 'CF' or r['hop'] != hop: continue
            positions = {role: [i for i, s in enumerate(r['steps']) if s['role'] == role]
                         for role in ('prerequisite', 'dependent')}
            if max(positions['prerequisite']) < min(positions['dependent']): label = 'prerequisite_then_dependent'
            elif max(positions['dependent']) < min(positions['prerequisite']): label = 'dependent_then_prerequisite'
            else: label = 'interleaved'
            counts[label] += 1
        cf_patterns[str(hop)] = dict(counts)
    return dict(two_hop_df_wrong_price=len(wrong), historical_price_matches=historical,
        historical_price_share=historical / len(wrong) if wrong else None,
        wrong_price_nonnumeric=nonnumeric,
        wrong_price_and_symbol=sum(not r['symbol_correct'] for r in wrong), cf_commit_patterns=cf_patterns)


def check_official(found, docs):
    from bfcl_eval.eval_checker.ast_eval.ast_checker import ast_checker
    from bfcl_eval.constants.enums import Language, ReturnFormat
    from bfcl_eval.model_handler.utils import default_decode_ast_prompting
    checked, parse_failures = 0, 0
    for r in found:
        if not r['parse_valid']:
            assert not r['full_call_correct']
            parse_failures += 1
            continue
        decoded = default_decode_ast_prompting('[' + r['text'] + ']', ReturnFormat.PYTHON)
        target = [{'place_order': {k: [v] for k, v in r['gold'].items()}}]
        result = ast_checker([docs['place_order']], decoded, target, Language.PYTHON, 'simple_python', 'qwen3-8b')
        if result['valid'] != r['full_call_correct']:
            raise RuntimeError(f'Official scoring disagreement for {r["run_id"]}: {result}')
        checked += 1
    return dict(ast_checked=checked, parse_failures_counted_as_errors=parse_failures, all_checked_scores_agree=True)


def analyze(trace):
    frozen = verify()
    provenance = json.loads((OUT / 'source_provenance.json').read_text())
    assert provenance['bfcl_version'] == metadata.version('bfcl-eval')
    for name, expected in provenance['source_sha256'].items():
        assert sha(data_path().parent / name) == expected, f'BFCL source changed: {name}'
    sources = rows(OUT / 'sources.jsonl')
    assert len(sources) == SOURCE_COUNT
    docs = json.loads((OUT / 'schemas.json').read_text())
    by_model, model_info, trace_hashes = {}, {}, {}
    for model in CONFIG['models']:
        found, expected = records(model, trace)
        if len(found) != len(expected) or len(found) != EXPECTED_DECODES:
            raise RuntimeError(f'Incomplete {model} main grid; do not perform interim inference')
        states, hashes = [], {}
        for shard in range(SHARDS_PER_MODEL):
            stem = trace_stem(model, trace, shard)
            state = json.loads((OUT / 'traces' / f'{stem}.state.json').read_text())
            subset = [r for r in found if source_shard(r) == shard]
            assert state['status'] == 'complete' and state['completed_rows'] == len(subset)
            assert state['contract']['expected_rows'] == len(subset)
            assert state['contract']['freeze_sha256'] == sha(OUT / 'freeze.json')
            assert all(r['meta']['settings'] == state['contract']['settings'] for r in subset)
            hashes[str(shard)] = sha(OUT / 'traces' / f'{stem}.jsonl')
            states.append(state)
        official = check_official(found, docs)
        by_model[model] = found
        trace_hashes[model] = hashes
        model_info[model] = dict(completed=len(found), independent_sources=SOURCE_COUNT, official=official,
            summed_worker_seconds=sum(s['total_seconds'] for s in states),
            longest_worker_seconds=max(s['total_seconds'] for s in states), decode_seconds=sum(r['seconds'] for r in found),
            gpu_names=sorted({r['meta']['gpu_name'] for r in found}),
            errors=error_summary(found, sources))
    vectors, descriptors = source_statistics(by_model, sources)
    keys = list(vectors)
    values = np.column_stack([vectors[k] for k in keys])
    center, bootstrap = bootstrap_means(values, [s['position_stratum'] for s in sources],
        CONFIG['bootstrap_replicates'], CONFIG['bootstrap_seed'])
    estimates = {k: dict(**descriptors[k], **interval(center[i], bootstrap[:, i], descriptors[k]['primary']))
                 for i, k in enumerate(keys)}
    layout_cells = []
    for model, found in by_model.items():
        for hop in (1, 2):
            for order in CONFIG['schedules']:
                for inp in ('orders_first', 'quotes_first'):
                    for out in ('symbol_first', 'price_first'):
                        cell = [r for r in found if (r['hop'], r['order'], r['input_layout'], r['output_layout']) == (hop, order, inp, out)]
                        assert len(cell) == SOURCE_COUNT
                        layout_cells.append(dict(model=model, hop=hop, order=order, input_layout=inp, output_layout=out,
                            count=len(cell), **{k: sum(r[k] for r in cell) for k in
                            ('dependent_correct', 'symbol_correct', 'both_fields_correct', 'full_call_correct', 'parse_valid')}))
    result = dict(scope='BFCL-derived held-out controlled study; not native BFCL leaderboard results',
        freeze_sha256=sha(OUT / 'freeze.json'), trace_sha256=trace_hashes,
        config=CONFIG, models=model_info, estimates=estimates, by_layout=layout_cells,
        analysis_environment=dict(numpy=np.__version__, bfcl=metadata.version('bfcl-eval')),
        units='Accuracy/contrast values are proportions; multiply by 100 for percentage points.')
    path = OUT / f'{trace}-summary.json'
    if path.exists() and json.loads(path.read_text()) != result: raise RuntimeError('Existing main summary differs')
    path.write_text(json.dumps(result, indent=2) + '\n')
    report = '# Main BFCL-derived controlled study\n\n'
    report += f'{SOURCE_COUNT} independent held-out states; {EXPECTED_DECODES} decodes per model. '
    report += 'All expected cells and frozen metadata verified; official scoring checked.\n\n'
    report += '## Primary dependent-price interaction\n\n'
    report += '`(PF − DF)two-hop − (PF − DF)one-hop`, averaged over four layouts per source.\n\n'
    report += '| Model | Estimate (pp) | 95% CI (pp) | Adjusted 97.5% CI (pp) | Positive adjusted interval |\n|---|---:|---|---|---|\n'
    for model in CONFIG['models']:
        r = estimates[f'{model}/dependent_correct/interaction']
        fmt = lambda ci: f'[{100 * ci[0]:.2f}, {100 * ci[1]:.2f}]'
        report += f'| {model} | {100*r["estimate"]:.2f} | {fmt(r["ci95"])} | {fmt(r["ci97_5_bonferroni"])} | {r["positive_adjusted_interval"]} |\n'
    report += '\nIntervals use the paired bootstrap of whole sources within anchor-position strata. '
    report += 'Adjusted intervals cover the two primary model-specific contrasts. Crossing zero is inconclusive.\n\n'
    report += '## Arm accuracy\n\n| Model | Outcome | Hop | PF (%) | DF (%) | CF (%) |\n|---|---|---|---:|---:|---:|\n'
    for model in CONFIG['models']:
        for metric in ('dependent_correct', 'full_call_correct'):
            for hop in (1, 2):
                percentages = [100 * estimates[f'{model}/{metric}/h{hop}/{o}']['estimate'] for o in CONFIG['schedules']]
                report += f'| {model} | {metric} | {hop} | ' + ' | '.join(f'{v:.2f}' for v in percentages) + ' |\n'
    report += '\nThe JSON summary contains secondary contrasts, layout cells, parse failures and error patterns. '
    report += 'These are controlled scaffolded tasks from one API family; they do not establish native BFCL generalization.\n'
    (OUT / f'{trace}-report.md').write_text(report)
    print('Wrote', path, 'and', OUT / f'{trace}-report.md')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--trace', default='main')
    analyze(parser.parse_args().trace)
