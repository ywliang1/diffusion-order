"""Build the current report bundle from saved analyses; never generate or rescore calls."""
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
import re
from string import Template
import subprocess
import sys
import zipfile

import numpy as np

from dlm import stats

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'results/final_report'
TEMPLATE = Path(__file__).with_name('final_report_template.md')
BFCL_TEMPLATE = Path(__file__).with_name('final_report_bfcl_template.md')
WRITING_TEMPLATE = Path(__file__).with_name('final_report_paper_poster_template.md')
REFERENCES = Path(__file__).with_name('final_report_references.bib')


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''): h.update(chunk)
    return h.hexdigest()


def json_rows(path):
    with path.open() as stream:
        for line in stream:
            if line.strip(): yield json.loads(line)


class Sources:
    def __init__(self):
        self.hashes = {}
        self.external_hashes = {}

    def path(self, relative):
        if relative.startswith('results/bfcl/'):
            raise ValueError('Archived BFCL inputs are excluded from the current evidence')
        path = ROOT / relative
        if not path.is_file() or path.stat().st_size == 0: raise FileNotFoundError(relative)
        self.hashes[relative] = sha256(path)
        return path

    def json(self, relative): return json.loads(self.path(relative).read_text())

    def rows(self, relative): return list(json_rows(self.path(relative)))

    def external(self, path, expected):
        """Verify an external pinned answer file; never trust an unpinned current copy."""
        path = Path(path)
        if path.is_relative_to(ROOT / 'results/bfcl'):
            raise ValueError('Archived BFCL inputs are excluded from the current evidence')
        found = sha256(path)
        if found != expected:
            raise ValueError(f'External source differs from the frozen BFCL snapshot: {path}')
        self.external_hashes[str(path)] = found
        return path


def h_copy(rows):
    failed = [r for r in rows if r['hop'] == 2 and r['order'] == 'DF' and not r['dependent_correct']]
    matches = 0
    for r in failed:
        dependent, = [f for f, role in r['roles'].items() if role == 'dependent']
        matches += r['fields'][dependent]['pred_raw'].strip() == r['target']['H'].strip()
    return dict(matches=int(matches), wrong_dependent=len(failed), share=matches / len(failed) if failed else None,
                total_two_hop_df=sum(r['hop'] == 2 and r['order'] == 'DF' for r in rows))


def position_effect(rows, exclude=False):
    rows = [r for r in rows if r['hop'] == 2 and r['order'] == 'CF'
            and not (exclude and r['direction'] == 'b' and r['layout'] == 'ab')]
    sources = sorted({r['source_id'] for r in rows})
    raw, adjusted, expected_design = [], [], None
    for source in sources:
        sub = sorted((r for r in rows if r['source_id'] == source), key=lambda r: (r['direction'], r['layout']))
        differences, design, ranks = [], [], []
        for r in sub:
            right, = [f for f in ('A', 'B') if r['position'][f] == 'right']
            left, = [f for f in ('A', 'B') if r['position'][f] == 'left']
            differences.append(r['ranks'][right] - r['ranks'][left])
            for f in ('A', 'B'):
                design.append([1, .5 if r['roles'][f] == 'dependent' else -.5,
                               .5 if r['position'][f] == 'right' else -.5, .5 if f == 'B' else -.5])
                ranks.append(r['ranks'][f])
        design = np.asarray(design)
        if expected_design is None: expected_design = design
        assert np.array_equal(design, expected_design) and np.linalg.matrix_rank(design) == 4
        raw.append(float(np.mean(differences)))
        adjusted.append(float(np.linalg.lstsq(design, ranks, rcond=None)[0][2]))
    return dict(n_traces=len(rows), n_fields=2 * len(rows), n_sources=len(sources),
        raw_right_minus_left=stats.cluster_bootstrap(raw, sources), role_field_adjusted=stats.cluster_bootstrap(adjusted, sources))


def paired_errors(scores, model, first, second):
    selected = {(r['item_id'], r['policy']): r for r in scores if r['model'] == model and r['format'] == 'python'}
    ids = sorted({i for i, p in selected if p == first})
    wins, losses = Counter(), Counter()
    for i in ids:
        a, b = selected[i, first], selected[i, second]
        if a['correct'] and not b['correct']: wins[b['error_class']] += 1
        if b['correct'] and not a['correct']: losses[a['error_class']] += 1
    return dict(model=model, first=first, second=second, questions=len(ids), wins=sum(wins.values()),
        losses=sum(losses.values()), error_class_in_first_wins=dict(wins), error_class_in_first_losses=dict(losses))


def descriptive_argument_rates(scores, items, config):
    """New descriptive CIs; reuse the frozen category-stratified resampling rule."""
    from experiments.bfcl.final_stage.native_main.stats import bootstrap_means
    ids = sorted(items)
    by = {(r['item_id'], r['policy']): r for r in scores if r['model'] == 'dream' and r['format'] == 'python'}
    values = np.array([[by[i, p]['error_class'] == 'argument_error' for p in ('CF', 'L2R')] for i in ids], dtype=float)
    center, boot = bootstrap_means(values, [items[i]['category'] for i in ids],
        config['bootstrap_replicates'], config['bootstrap_seed'])
    return {p: dict(errors=int(values[:, j].sum()), items=len(ids), rate=float(center[j]),
                   ci95=np.quantile(boot[:, j], [.025, .975]).tolist()) for j, p in enumerate(('CF', 'L2R'))}


def example_choices(scores, items):
    by = {(r['model'], r['item_id'], r['format'], r['policy']): r for r in scores}
    definitions = [
        ('llada_call_count', 'LLaDA: CF succeeds where L2R returns the wrong number of calls', 'llada', 'CF', 'L2R', 'wrong_call_count'),
        ('dream_argument', 'Dream: L2R succeeds where CF has an argument error', 'dream', 'L2R', 'CF', 'argument_error'),
        ('npf_improvement', 'Dream: NPF succeeds where CF fails parsing', 'dream', 'NPF', 'CF', 'parse_error'),
        ('npf_regression', 'LLaDA: an NPF regression on function selection', 'llada', 'CF', 'NPF', 'wrong_function'),
    ]
    chosen = []
    for tag, title, model, first, second, error in definitions:
        used = {c['item_id'] for c in chosen}
        candidates = [i for i in items if i not in used and by[model, i, 'python', first]['correct']
            and not by[model, i, 'python', second]['correct'] and by[model, i, 'python', second]['error_class'] == error]
        if not candidates: raise RuntimeError(f'Missing illustrative category: {tag}')
        item_id = min(candidates, key=lambda i: (len(json.dumps(items[i]['native_entry']['question'])), i))
        chosen.append(dict(tag=tag, title=title, model=model, item_id=item_id, first=first, second=second,
                           run_ids=[by[model, item_id, 'python', p]['run_id'] for p in (first, second)]))
    return chosen


def fence(text, language='text'):
    longest = max([len(s) for s in re.findall(r'`+', text)] + [2])
    marker = '`' * max(3, longest + 1)
    return marker + language + '\n' + text + ('' if text.endswith('\n') else '\n') + marker


def render_examples(choices, items, scores, traces):
    by_score = {r['run_id']: r for r in scores}
    text = '# Native held-out input/output examples\n\n'
    text += ('These are literal saved native-main responses, selected after evaluation for illustration. '
        'For each stated error category, select the shortest original question not already illustrated (ID breaks ties). '
        'They include an NPF regression and are not a random sample or additional hypothesis test. '
        'The full native function documentation was supplied during generation; compact signatures below summarize it. '
        'Outputs below are the entire scored EOS-cropped text, without repair or first-call extraction.\n\n')
    for c in choices:
        item = items[c['item_id']]
        text += f'## {c["title"]}\n\nQuestion `{c["item_id"]}`; category `{item["category"]}`; model `{c["model"]}`.\n\n'
        text += 'Original request/messages:\n\n' + fence(json.dumps(item['native_entry']['question'], ensure_ascii=False, indent=2), 'json') + '\n\n'
        signatures = []
        for f in item['eval_functions']:
            params = f['parameters']
            fields = ', '.join(f'{k}: {v.get("type", "unspecified")}' + ('' if k in params['required'] else ' (optional)')
                               for k, v in params['properties'].items())
            signatures.append(f'{f["name"]}({fields})')
        text += 'Candidate function signature summaries:\n\n' + fence('\n'.join(signatures)) + '\n\n'
        for rid in c['run_ids']:
            r, scored = traces[rid], by_score[rid]
            assert r['item_id'] == c['item_id'] and r['model'] == c['model'] and r['format'] == 'python'
            text += f'**{r["policy"]}: {"correct" if scored["correct"] else scored["error_class"]}.** Run ID: `{rid}`.\n\n'
            text += fence(r['text']) + '\n\n'
        text += 'The error label is the official checker classification; it can mask additional errors.\n\n'
        if c['tag'] == 'dream_argument':
            text += ('In this case the CF text also has structural problems. The official parser/checker '
                     'classifies it as an argument error; that label does not certify grammatical Python.\n\n')
    return text


def table(headers, rows):
    return '\n'.join(['| ' + ' | '.join(headers) + ' |', '| ' + ' | '.join('---' for _ in headers) + ' |']
                     + ['| ' + ' | '.join(str(x) for x in row) + ' |' for row in rows])


def interval_text(estimate, lo=None, hi=None, scale=100, digits=2, signed=True):
    if lo is None:
        estimate, lo, hi = estimate['mean'], estimate['lo'], estimate['hi']
    fmt = f'{{:{"+" if signed else ""}.{digits}f}}'
    return fmt.format(scale * estimate) + ' [' + fmt.format(scale * lo) + ', ' + fmt.format(scale * hi) + ']'


def write_csv(path, records):
    if not records: raise ValueError('Cannot write an empty table')
    path.parent.mkdir(parents=True, exist_ok=True)
    keys = list(records[0])
    if any(set(r) != set(keys) for r in records): raise ValueError('Inconsistent table columns')
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=keys)
    writer.writeheader(); writer.writerows(records)
    path.write_text(stream.getvalue())


def gather():
    from experiments.bfcl.final_stage.main.run import verify as verify_controlled
    from experiments.bfcl.final_stage.native_main.prepare import verify as verify_native
    from experiments.bfcl.final_stage.native_main.analyze import outcome_vectors
    controlled_freeze, native_freeze = verify_controlled(), verify_native()
    src = Sources()
    controlled = src.json('results/bfcl_final/main_v1/main-summary.json')
    native = src.json('results/bfcl_final/native_main_v1/main_summary.json')
    scores = src.rows('results/bfcl_final/native_main_v1/main_scores.jsonl')
    items = {r['id']: r for r in src.rows('results/bfcl_final/native_main_v1/test.jsonl')}
    audit = src.json('results/bfcl_final/native_main_v1/evaluation_audit.json')
    assert audit['all_passed'] and audit['raw_predictions_unchanged_from_pre_evaluation_audit']
    assert len(scores) == len({r['run_id'] for r in scores}) == 2400 and len(items) == 200
    assert sha256(ROOT / 'results/bfcl_final/native_main_v1/main_scores.jsonl') == native['scores_sha256'] == audit['scores_sha256']
    ids, vectors, descriptors = outcome_vectors(scores, items)
    for key, vector in vectors.items():
        if not np.isclose(vector.mean(), native['estimates'][key]['estimate'], rtol=1e-10, atol=1e-15):
            raise ValueError(f'Native estimate differs from saved scores: {key}')
        if descriptors[key]['primary']:
            for name in ('wins', 'losses', 'exact_paired_p', 'p_bonferroni'):
                if not np.isclose(descriptors[key][name], native['estimates'][key][name], rtol=1e-10, atol=1e-15):
                    raise ValueError(f'Native paired test differs: {key}/{name}')
    assert len([r for r in native['estimates'].values() if r['primary']]) == 6
    for c in native['cells']:
        if c['category'] != 'all': continue
        sub = [r for r in scores if (r['model'], r['format'], r['policy']) == (c['model'], c['format'], c['policy'])]
        assert len(sub) == c['count'] == c['error_rate_denominator'] == 200
        assert sum(r['correct'] for r in sub) == c['correct']
        assert dict(Counter(r['error_class'] for r in sub)) == c['error_counts']
    for m in ('llada', 'dream'):
        assert controlled['models'][m]['completed'] == 9600 and controlled['models'][m]['independent_sources'] == 400
    assert controlled['freeze_sha256'] == sha256(src.path('results/bfcl_final/main_v1/freeze.json'))
    assert native['freeze_sha256'] == sha256(src.path('results/bfcl_final/native_main_v1/freeze.json'))
    # Check every raw file identified by the fresh analyses. Nothing is regenerated.
    for model, hashes in controlled['trace_sha256'].items():
        for shard, expected in hashes.items():
            p = src.path(f'results/bfcl_final/main_v1/traces/main-{model}-shard{int(shard):02d}of04.jsonl')
            assert src.hashes[str(p.relative_to(ROOT))] == expected
    for relative, expected in native['trace_sha256'].items():
        p = src.path('results/bfcl_final/native_main_v1/' + relative)
        assert src.hashes[str(p.relative_to(ROOT))] == expected
    exp4 = src.json('results/exp4/summary.json')
    stage3 = src.json('results/stage3/summary.json')
    rq1 = src.json('results/rq1/summary.json')
    rq1_three = src.json('results/rq1_3f/summary.json')
    rerun = src.json('results/stage3_rerun/compare.json')
    assert sum(r['matched_ids'] for r in rerun.values()) == 9600
    assert all(r['matched_ids'] == r['identical_commit_sequence'] == r['identical_probabilities'] for r in rerun.values())
    exp4_rows = {m: src.rows(f'results/exp4/traces/main-{m}.jsonl') for m in ('llada', 'dream')}
    for model, found in exp4_rows.items():
        expected_sources = exp4[model]['h2']['two_hop']['n_clusters']
        assert len({r['source_id'] for r in found}) == expected_sources
        assert sum(r['hop'] == 2 and r['order'] == 'DF' for r in found) == 4 * expected_sources
    copies = {m: h_copy(rs) for m, rs in exp4_rows.items()}
    positions = dict(all_cells=position_effect(exp4_rows['llada']),
                     excluding_direction_b_layout_ab=position_effect(exp4_rows['llada'], True))
    from experiments.final_report_bfcl import collect, example_packets, render_examples as expanded_examples
    bfcl_detail, choices, traces, answers = collect(src, controlled, native, scores, items, example_choices(scores, items))
    packets = example_packets(choices, items, scores, traces, answers)
    for name in ('main_v1', 'native_main_v1'):
        for artifact in ('report.md',): src.path(f'results/bfcl_final/{name}/{artifact}')
    for relative in (
        'results/bfcl_final/main_v1/completion_audit_final.json',
        'results/bfcl_final/main_v1/design_decision.json',
        'results/bfcl_final/native_main_v1/main_quality_notes.json',
        'results/bfcl_final/native_main_v1/source_provenance.json',
        'results/bfcl_final/native_main_v1/promotion_audit.json',
        'experiments/bfcl/final_stage/main/PREREG.md',
        'experiments/bfcl/final_stage/native_main/PREREG.md',
        'experiments/bfcl/final_stage/native_v2/DEV_PROTOCOL.md',
        'experiments/exp4/DECISIONS.md', 'experiments/stage3/DECISIONS.md',
        'experiments/rq1_3f/DECISIONS.md',
    ): src.path(relative)
    archive = OUT / 'archive/pre_fresh_bfcl/MANIFEST.json'
    archived = json.loads(archive.read_text())
    for r in archived['files']:
        assert sha256(ROOT / r['archive_path']) == r['sha256'], 'historical archive changed'
    rates = descriptive_argument_rates(scores, items, native['config'])
    pairs = [paired_errors(scores, m, a, b) for m in ('llada', 'dream')
             for a, b in (('CF', 'L2R'), ('NPF', 'CF'), ('NPF', 'L2R'))]
    figures = {}
    for path in sorted((ROOT / 'results/figures').glob('*')):
        if path.suffix not in ('.pdf', '.png'): continue
        stem = path.stem
        scope = ('archived BFCL; exclude from fresh native results' if stem.startswith('bfcl_')
                 else 'earlier synthetic study; not a fresh native BFCL figure')
        figures[str(path.relative_to(ROOT))] = dict(sha256=sha256(path), scope=scope)
    diagnostics = dict(schema_version=3, scope='Final report evidence bundle; earlier synthetic studies and fresh BFCL studies remain separate',
        earlier_synthetic=dict(exp4=exp4, stage3=stage3, rq1=rq1, rq1_three_field=rq1_three,
            stage3_same_hardware_rerun=rerun, exp4_wrong_df_h_copies=copies, exp4_cf_position_sensitivity=positions),
        controlled_main=controlled, native_main=native, native_paired_error_transitions=pairs,
        native_dream_python_argument_errors=rates, illustrative_examples=choices, figures=figures,
        bfcl_details=bfcl_detail, literal_example_packets=packets,
        new_descriptive_analysis='Category contingency tables, JSON-route disagreements, NPF/EOS/runtime summaries, paired errors and category-stratified 95% argument-error CIs; no new confirmatory tests.',
        provenance=dict(source_base_commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
            branch=subprocess.check_output(['git', 'branch', '--show-current'], cwd=ROOT, text=True).strip(),
            controlled_freeze_sha256=controlled['freeze_sha256'], native_freeze_sha256=native['freeze_sha256'],
            analysis_code_sha256={str(p.relative_to(ROOT)): sha256(p) for p in
                (Path(__file__), Path(__file__).with_name('final_report.py'), TEMPLATE, BFCL_TEMPLATE, WRITING_TEMPLATE, REFERENCES,
                 Path(__file__).with_name('final_report_bfcl.py'), ROOT / 'docs/background.md',
                 ROOT / 'dlm/stats.py', ROOT / 'experiments/bfcl/final_stage/native_main/stats.py')},
            report_environment=dict(python=sys.version.split()[0], numpy=np.__version__),
            inputs_sha256=src.hashes, external_answer_files_sha256=src.external_hashes,
            historical_archive_manifest_sha256=sha256(archive)))
    return diagnostics, expanded_examples(packets, bfcl_detail['controlled_illustration'], fence, table), controlled_freeze, native_freeze


def context_and_tables(d):
    controlled, native, earlier = d['controlled_main'], d['native_main'], d['earlier_synthetic']
    est = native['estimates']
    cells = [c for c in native['cells'] if c['category'] == 'all']
    tables, context = {}, {}
    primary = []
    for model in ('llada', 'dream'):
        r = controlled['estimates'][f'{model}/dependent_correct/interaction']
        primary.append(dict(model=model, estimate_pp=100*r['estimate'], ci95_lo_pp=100*r['ci95'][0],
            ci95_hi_pp=100*r['ci95'][1], adjusted_lo_pp=100*r['ci97_5_bonferroni'][0], adjusted_hi_pp=100*r['ci97_5_bonferroni'][1], independent_states=400))
    tables['controlled_primary.csv'] = primary
    context['controlled_primary'] = table(['Model', 'Interaction (pp)', '95% CI', 'Adjusted 97.5% CI'],
        [[r['model'], f"{r['estimate_pp']:+.2f}", f"[{r['ci95_lo_pp']:.2f}, {r['ci95_hi_pp']:.2f}]",
          f"[{r['adjusted_lo_pp']:.2f}, {r['adjusted_hi_pp']:.2f}]"] for r in primary])
    accuracy, rows = [], []
    for model in ('llada', 'dream'):
        for hop in (1, 2):
            values = []
            for order in ('PF', 'DF', 'CF'):
                r = controlled['estimates'][f'{model}/dependent_correct/h{hop}/{order}']
                accuracy.append(dict(model=model, hop=hop, policy=order, accuracy=r['estimate'], source_count=400, decodes=1600))
                values.append(f"{100*r['estimate']:.2f}%")
            rows.append([model, 'one-hop control' if hop == 1 else 'two-hop', *values])
    tables['controlled_accuracy.csv'] = accuracy
    context['controlled_accuracy'] = table(['Model', 'Task', 'PF', 'DF', 'CF'], rows)
    context['controlled_errors'] = table(['Model', 'Wrong two-hop DF prices', 'Historical-price copies', 'Share'],
        [[m, controlled['models'][m]['errors']['two_hop_df_wrong_price'], controlled['models'][m]['errors']['historical_price_matches'],
          f"{100*controlled['models'][m]['errors']['historical_price_share']:.1f}%"] for m in ('llada', 'dream')])
    context['cf_patterns'] = table(['Model', 'Complete prerequisite first', 'Complete dependent first', 'Interleaved'],
        [[m, *[controlled['models'][m]['errors']['cf_commit_patterns']['2'].get(k, 0)
               for k in ('prerequisite_then_dependent', 'dependent_then_prerequisite', 'interleaved')]] for m in ('llada', 'dream')])
    context['native_python'] = table(['Model', 'CF', 'L2R', 'NPF'],
        [[m, *[f"{100*est[f'{m}/python/{p}/correct']['estimate']:.1f}%" for p in ('CF', 'L2R', 'NPF')]] for m in ('llada', 'dream')])
    context['qwen_python'] = f"{100*est['qwen/python/AR/correct']['estimate']:.1f}%"
    records, rows = [], []
    for key, r in est.items():
        if not r['primary']: continue
        records.append(dict(model=r['model'], comparison=r['comparison'], difference_pp=100*r['estimate'],
            ci95_lo_pp=100*r['ci95'][0], ci95_hi_pp=100*r['ci95'][1], adjusted_lo_pp=100*r['ci_bonferroni'][0],
            adjusted_hi_pp=100*r['ci_bonferroni'][1], paired_wins=r['wins'], paired_losses=r['losses'],
            exact_p=r['exact_paired_p'], adjusted_p=r['p_bonferroni'], reject=r['reject_familywise_05']))
        ci = lambda values: f'[{100*values[0]:.1f}, {100*values[1]:.1f}]'
        rows.append([r['model'], r['comparison'], f"{100*r['estimate']:+.1f}", f"{r['wins']}/{r['losses']}",
                     ci(r['ci95']), ci(r['ci_bonferroni']), f"{r['p_bonferroni']:.3g}"])
    tables['native_primary.csv'] = records
    context['native_primary'] = table(['Model', 'First − second', 'Difference (pp)', 'Wins/losses', '95% CI', 'Adjusted CI', 'Adjusted exact p'], rows)
    tables['native_accuracy.csv'] = [dict(model=c['model'], format=c['format'], policy=c['policy'], questions=c['count'],
        correct=c['correct'], accuracy=c['correct']/c['count'], official_pipeline_correct=c['official_pipeline_correct'],
        official_pipeline_accuracy=c['official_pipeline_correct']/c['count'], parse_valid=c['parse_valid']) for c in cells]
    context['native_json'] = table(['Model', 'Policy', 'Strict JSON reader + official AST', 'Unmodified official JSON pipeline'],
        [[c['model'], c['policy'], f"{100*c['correct']/c['count']:.1f}%", f"{100*c['official_pipeline_correct']/c['count']:.1f}%"]
         for c in cells if c['format'] == 'json'])
    errors = [dict(model=c['model'], format=c['format'], policy=c['policy'], questions=c['count'],
        **{k: c['error_counts'].get(k, 0) for k in ('correct', 'parse_error', 'wrong_function', 'wrong_call_count', 'argument_error')}) for c in cells]
    tables['native_errors.csv'] = errors
    context['native_errors'] = table(['Model', 'Policy', 'Correct', 'Parse error', 'Wrong function', 'Wrong call count', 'Argument error'],
        [[r['model'], r['policy'], *[r[k] for k in ('correct', 'parse_error', 'wrong_function', 'wrong_call_count', 'argument_error')]]
         for r in errors if r['format'] == 'python'])
    rates = d['native_dream_python_argument_errors']
    context['native_argument_rates'] = table(['Dream Python policy', 'Argument errors / all questions', 'Rate', 'Descriptive 95% CI'],
        [[p, f"{v['errors']}/{v['items']}", f"{100*v['rate']:.1f}%", f"[{100*v['ci95'][0]:.1f}, {100*v['ci95'][1]:.1f}]%"] for p, v in rates.items()])
    context['paired_errors'] = table(['Model', 'Comparison', 'First-policy wins', 'Second-policy errors in those wins: parse / count / argument', 'First-policy losses'],
        [[r['model'], r['first']+' − '+r['second'], r['wins'], ' / '.join(str(r['error_class_in_first_wins'].get(k, 0)) for k in ('parse_error', 'wrong_call_count', 'argument_error')), r['losses']]
         for r in d['native_paired_error_transitions']])
    tables['native_paired_errors.csv'] = [dict(model=r['model'], first=r['first'], second=r['second'], wins=r['wins'], losses=r['losses'],
        **{f'{side}_{k}': r[f'error_class_in_first_{side}'].get(k, 0) for side in ('wins', 'losses')
           for k in ('parse_error', 'wrong_function', 'wrong_call_count', 'argument_error')}) for r in d['native_paired_error_transitions']]
    context['npf_boundaries'] = table(['Model', 'NPF transitions / 200', 'Full L2R fallbacks', 'Transitions with argument spill'],
        [[c['model'], f"{c['npf_transitions']}/200", c['npf_fallbacks'], f"{c['npf_argument_spill']}/{c['npf_transitions']}"]
         for c in cells if c['format'] == 'python' and c['policy'] == 'NPF'])
    historical = []
    for model, r in earlier['exp4'].items():
        historical.append(dict(model=model, setting='Exp 4', value_tokens=1, rows=r['sizes'][0],
            sources=r['h2']['two_hop']['n_clusters'], two_hop=r['h2']['two_hop'], one_hop=r['h2']['one_hop'], interaction=r['h2']['interaction']))
    for arm, r in earlier['stage3'].items():
        model, k = arm.split(' k=')
        historical.append(dict(model=model, setting='Stage 3', value_tokens=int(k), rows=r['size'],
            sources=r['pf_df_two']['n_clusters'], two_hop=r['pf_df_two'], one_hop=r['pf_df_one'], interaction=r['hop_x_order']))
    context['earlier_h2'] = table(['Study', 'Model', 'Value tokens', 'Rows', 'Sources', 'PF−DF two-hop (pp)', 'PF−DF control (pp)', 'Interaction (pp)'],
        [[r['setting'], r['model'], r['value_tokens'], r['rows'], r['sources'], *[interval_text(r[k], digits=1) for k in ('two_hop', 'one_hop', 'interaction')]] for r in historical])
    tables['earlier_synthetic_h2.csv'] = [dict(study=r['setting'], model=r['model'], value_tokens=r['value_tokens'], table_rows=r['rows'], sources=r['sources'],
        **{f'{k}_{v}': r[k][v] for k in ('two_hop', 'one_hop', 'interaction') for v in ('mean', 'lo', 'hi')}) for r in historical]
    context['rq1'] = table(['Model', 'Position: right − left', 'Role: dependent − prerequisite'],
        [[m, interval_text(r['bootstrap']['position'], scale=1, digits=3), interval_text(r['bootstrap']['role'], scale=1, digits=3)] for m, r in earlier['rq1'].items()])
    context['rq1_three'] = table(['Arm', 'Two-hop role × slot DiD', 'One-hop control DiD', 'Two-hop PL interaction'],
        [[arm, interval_text(r['did'], scale=1, digits=3), interval_text(r['one_hop_did'], scale=1, digits=3),
          interval_text(r['pl_interaction'], scale=1, digits=3)] for arm, r in earlier['rq1_three_field'].items()])
    context['exp4_copies'] = table(['Model', 'Target-row h copies / wrong DF dependent answers', 'Share', 'All two-hop DF items'],
        [[m, f"{r['matches']}/{r['wrong_dependent']}", f"{100*r['share']:.2f}%", r['total_two_hop_df']] for m, r in earlier['exp4_wrong_df_h_copies'].items()])
    pos = earlier['exp4_cf_position_sensitivity']
    context['exp4_position'] = table(['Estimator (normalized rank)', 'All cells', 'Excluding direction-b × layout-ab'],
        [[label, *[interval_text(pos[key][metric], scale=1, digits=3) for key in ('all_cells', 'excluding_direction_b_layout_ab')]]
         for label, metric in [('Raw source-averaged right − left', 'raw_right_minus_left'), ('Adjusted for role and field identity', 'role_field_adjusted')]])
    context['controlled_freeze'] = d['provenance']['controlled_freeze_sha256']
    context['native_freeze'] = d['provenance']['native_freeze_sha256']
    context['base_commit'] = d['provenance']['source_base_commit']
    context['annotation_defect_count'] = str(len(native['quality']['annotation_defects']))
    return context, tables


README = '''# Current final-report bundle

Start with [background.md](../../docs/background.md) for a plain-language introduction,
then [report.md](report.md) for the scientific narrative. This bundle contains the
evidence and writing material for a bounded course paper; final related-work review,
ACL assembly, fresh BFCL graphics and poster layout remain separate work.
No new experiments are required to reproduce this bundle.

- [bfcl_details.md](bfcl_details.md): complete BFCL methods, sampling/grouping, all
  categories, paired contingency tables, both JSON routes, errors, NPF/EOS and runtime.
- [paper_poster_guide.md](paper_poster_guide.md): claim boundaries, draft abstract,
  methods paragraph, paper structure, poster panels, captions and presentation explanations.
- [examples.md](examples.md): eight native cases and one matched controlled case,
  with literal inputs, full function documentation, original accepted answers and outputs.
- [bfcl_examples.json](bfcl_examples.json): machine-readable native example packets.
- [references.bib](references.bib): verified BFCL paper and pinned checkpoint references.
- [tables/](tables/): CSV exports for the controlled main, native Python/JSON accuracy,
  all six native primary comparisons, categories, parser disagreements, paired outcomes,
  errors, runtime/length, NPF/EOS diagnostics, layouts and earlier synthetic H2 results.
  CSV accuracy/effect fields state their units in names.
- [diagnostics.json](diagnostics.json): structured source-backed results, recomputed
  earlier synthetic diagnostics, new descriptive error summaries and input/code hashes.
- [validation.json](validation.json): score/table/link/provenance checks and output hashes.
- [archive/pre_fresh_bfcl/](archive/pre_fresh_bfcl/README.md): exact copies of the previous
  report, diagnostics, figure-validation record and generator. Archived BFCL results
  do not enter the new BFCL evidence.

`paper_poster_materials.zip` is the refreshed writing handoff. Its internal manifest
records every included file hash and identifies the older synthetic figures. It
excludes archived BFCL plots/results and all model weights/raw generation traces.
The root `poster_materials.zip` predates the fresh BFCL studies; use the new archive.

Rebuild from the repository root:

```bash
.venv/bin/python -m experiments.final_report
```

The command requires the completed fresh controlled and native analyses. It does not
generate calls, run official scoring, recompute primary bootstraps, modify scientific
freezes or regenerate any figure. It verifies all raw hashes recorded by the fresh
analyses, rechecks native arm/test identities, and recomputes only labeled secondary
diagnostics from existing traces/scores. Missing or inconsistent inputs fail the build.

`task_example.pdf` and `pf_df_gap.pdf` under `results/figures/` describe the earlier
synthetic tasks. Existing `bfcl_errors`/`bfcl_commit_heatmap` figures are from the
archived BFCL study and should not illustrate fresh native-main results.

Test the reporting helpers:

```bash
.venv/bin/python -m pytest tests/test_final_report_bundle.py -q
```
'''

ARCHIVE_README = '''# Historical pre-fresh-BFCL report bundle

The four files listed in [MANIFEST.json](MANIFEST.json) are byte-exact copies of the
old `results/final_report/{report.md,diagnostics.json,validation.json}` and
`experiments/final_report.py`. The manifest records original paths and SHA256 hashes.
They preserve prior diagnostics and figure styling/provenance; they are not current
BFCL findings. Archived report links/commands refer to their original locations and
software, not this directory's current location.

The old generator is preserved as source history, not a current entry point. Use
`python -m experiments.final_report` from the repository environment to rebuild the
new bundle. Rewriting this bundle does not modify the historical files.

The former archived BFCL argument-error rates use 400 outputs/order; the fresh native
main uses 200 original questions/arm and different prompts/budgets. Never pool those
samples or treat their scores as the same experiment.
'''


def local_links(text, document):
    """Validate local Markdown targets, ignoring literal fenced examples."""
    visible, fence_size = [], None
    for line in text.splitlines():
        match = re.match(r'^\s*(`{3,})', line)
        if match:
            if fence_size is None: fence_size = len(match[1])
            elif len(match[1]) >= fence_size: fence_size = None
            continue
        if fence_size is None: visible.append(line)
    checked = []
    for target in re.findall(r'\[[^\]\n]+\]\(([^)\n]+)\)', '\n'.join(visible)):
        target = target.strip('<>')
        if target.startswith(('https://', 'http://', '#')): continue
        relative = target.split('#', 1)[0]
        if not (document.parent / relative).exists(): raise ValueError(f'Broken link in {document}: {target}')
        checked.append(target)
    return checked


def writing_handoff(outputs, diagnostics):
    """Deterministic, current-evidence writing archive; not a full runtime archive."""
    extra = [ROOT / 'docs/background.md', ROOT / 'docs/experiment_walkthrough.md', OUT / 'validation.json']
    extra += [ROOT / 'results/figures' / (name + extension)
              for name in ('task_example', 'pf_df_gap') for extension in ('.pdf', '.png')]
    for folder in ('main_v1', 'native_main_v1'):
        extra += list((ROOT / 'results/bfcl_final' / folder).glob('*.json'))
        extra.append(ROOT / 'results/bfcl_final' / folder / 'report.md')
    extra += [ROOT / 'results/bfcl_final/native_main_v1/test.jsonl']
    for folder in ('exp4', 'rq1', 'rq1_3f', 'stage3'):
        extra += [ROOT / 'results' / folder / name for name in ('report.md', 'summary.json')]
    for folder in ('main', 'native_main'):
        extra.append(ROOT / 'experiments/bfcl/final_stage' / folder / 'PREREG.md')
    for folder in ('exp4', 'stage3', 'rq1_3f'):
        extra += [ROOT / 'experiments' / folder / name for name in ('PREREG.md', 'DECISIONS.md')]
    files = sorted(set(outputs + extra))
    entries = {str(p.relative_to(ROOT)): p.read_bytes() for p in files}
    assert not any(name.startswith('results/bfcl/') or '/traces/' in name or '/weights/' in name for name in entries)
    manifest = dict(scope='Current paper/poster writing handoff; excludes archived BFCL evidence, raw generation traces and model weights',
        files_sha256={name: hashlib.sha256(value).hexdigest() for name, value in entries.items()},
        figure_scope={name: diagnostics['figures'][name]['scope'] for name in entries if name.startswith('results/figures/')},
        note='Some original-source links require the full repository. This is not a standalone experiment reproduction package.')
    entries['HANDOFF_MANIFEST.json'] = (json.dumps(manifest, indent=2) + '\n').encode()
    entries['HANDOFF_README.md'] = (
        '# Current NLP project writing materials\n\n'
        'Begin with docs/background.md, then results/final_report/README.md.\n'
        'Fresh BFCL main results are under results/bfcl_final and summarized in the expanded final report.\n'
        'Included task_example/pf_df_gap figures describe earlier synthetic tasks; no native BFCL graphic is supplied.\n'
        'The old root poster_materials.zip and its archived BFCL plots are superseded for current writing.\n'
        'Read HANDOFF_MANIFEST.json for file hashes and scope. Full reruns require the original repository,\n'
        'pinned environments, weights, simulator/source packages and raw traces.\n').encode()
    target = OUT / 'paper_poster_materials.zip'
    with zipfile.ZipFile(target, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name, value in sorted(entries.items()):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, value, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
        for name, value in entries.items():
            assert archive.read(name) == value
    (OUT / 'paper_poster_materials.sha256').write_text(sha256(target) + '  paper_poster_materials.zip\n')
    return len(entries)


def main():
    d, examples, controlled_freeze, native_freeze = gather()
    context, tables = context_and_tables(d)
    from experiments.final_report_bfcl import tables_and_context
    detail_context, detail_tables = tables_and_context(d['bfcl_details'], d['controlled_main'], d['native_main'], table, interval_text)
    context.update(detail_context)
    assert not (set(tables) & set(detail_tables))
    tables.update(detail_tables)
    context['revisions'] = table(['Model', 'Pinned revision'], [[m, '`'+v+'`'] for m, v in native_freeze['models'].items()])
    rendered = Template(TEMPLATE.read_text()).substitute(context)
    bfcl_rendered = Template(BFCL_TEMPLATE.read_text()).substitute(context)
    writing_rendered = Template(WRITING_TEMPLATE.read_text()).substitute(context)
    for heading in ('## 1. Main conclusion', '## 4. Fresh controlled main results',
                    '## 5. Native held-out main results', '## 6. Earlier synthetic evidence',
                    '## 7. Claims, limitations and scope', '## 8. Reproducibility and figure use'):
        assert heading in rendered
    assert len(tables['native_primary.csv']) == 6 and len(tables['native_accuracy.csv']) == 12
    assert len(tables['earlier_synthetic_h2.csv']) == 6 and len(tables['controlled_primary.csv']) == 2
    assert not any(p.startswith('results/bfcl/') for p in d['provenance']['inputs_sha256'])
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'README.md').write_text(README)
    (OUT / 'archive/pre_fresh_bfcl/README.md').write_text(ARCHIVE_README)
    (OUT / 'report.md').write_text(rendered)
    (OUT / 'bfcl_details.md').write_text(bfcl_rendered)
    (OUT / 'paper_poster_guide.md').write_text(writing_rendered)
    (OUT / 'examples.md').write_text(examples)
    (OUT / 'bfcl_examples.json').write_text(json.dumps(d['literal_example_packets'], ensure_ascii=False, indent=2) + '\n')
    (OUT / 'references.bib').write_text(REFERENCES.read_text())
    (OUT / 'diagnostics.json').write_text(json.dumps(d, indent=2) + '\n')
    for name, records in tables.items(): write_csv(OUT / 'tables' / name, records)
    outputs = [OUT / name for name in ('report.md', 'bfcl_details.md', 'paper_poster_guide.md', 'examples.md',
        'bfcl_examples.json', 'references.bib', 'README.md', 'diagnostics.json')]
    outputs += [OUT / 'tables' / name for name in tables]
    links = {}
    documents = [p for p in outputs if p.suffix == '.md'] + [ROOT / 'docs/background.md', OUT / 'archive/pre_fresh_bfcl/README.md']
    for path in documents:
        links[str(path.relative_to(ROOT))] = local_links(path.read_text(), path)
    for relative, value in d['figures'].items():
        assert sha256(ROOT / relative) == value['sha256'], 'a figure changed during report generation'
    for name, records in tables.items():
        with (OUT / 'tables' / name).open() as stream:
            assert len(list(csv.DictReader(stream))) == len(records)
    validation = dict(schema_version=3, all_passed=True,
        scope='Report/data provenance and consistency; no new model run, official rescoring, primary bootstrap analysis or PDF layout audit',
        checks=dict(controlled_freeze_verified=True, native_freeze_verified=True,
            controlled_complete_decodes=19200, native_complete_scores=2400,
            native_questions_per_arm=200, native_primary_comparisons=6,
            fresh_raw_trace_and_state_hashes_match_analyses=True,
            native_estimates_and_paired_tests_recomputed_from_scores=True,
            native_error_denominators_verified=True, archive_exact_hashes_verified=True,
            archived_bfcl_results_excluded_from_evidence=True, all_local_links_resolve=True,
            all_csv_row_counts_match=True, examples_literal_saved_responses=True,
            native_category_results_verified=True, paired_contingency_tables_complete=True,
            full_prompt_and_accepted_answer_examples=True, original_answer_file_hashes_verified=True,
            native_runtime_and_eos_diagnostics_from_saved_traces=True,
            new_descriptive_diagnostics_labeled=True, figures_unchanged=True),
        tables={name: len(records) for name, records in tables.items()}, local_links=links,
        inputs_sha256=d['provenance']['inputs_sha256'],
        external_answer_files_sha256=d['provenance']['external_answer_files_sha256'],
        output_sha256={str(p.relative_to(OUT)): sha256(p) for p in outputs})
    (OUT / 'validation.json').write_text(json.dumps(validation, indent=2) + '\n')
    files = writing_handoff(outputs, d)
    print('Rebuilt expanded reports,', len(d['illustrative_examples']), 'native examples plus a controlled example,', len(tables), 'CSV tables, diagnostics and validation.')
    print('Current paper/poster handoff:', files, 'files.')
    print('Controlled/native scientific freezes, original predictions, archive and figures remain unchanged.')


if __name__ == '__main__':
    main()
