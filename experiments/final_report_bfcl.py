"""Secondary BFCL reporting diagnostics, computed only from frozen saved results.

This module does not import a model, call an evaluator, change a scientific freeze,
or rerun primary inference. New tables are descriptive unless copied from a frozen
primary analysis. Values called rates always retain the full selected denominator.
"""
from collections import Counter, defaultdict
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CATEGORIES = ('simple_python', 'live_simple', 'live_multiple')
POLICY_PAIRS = (('CF', 'L2R'), ('NPF', 'CF'), ('NPF', 'L2R'))


def paired_outcomes(scores, model, first, second, category=None):
    by = {(r['item_id'], r['policy']): r for r in scores
          if r['model'] == model and r['format'] == 'python'
          and (category is None or r['category'] == category)}
    ids = sorted(i for i, policy in by if policy == first)
    if not ids:
        raise ValueError('Paired outcomes require at least one question')
    if {i for i, policy in by if policy == second} != set(ids):
        raise ValueError('Paired outcomes require identical question sets')
    counts = Counter((bool(by[i, first]['correct']), bool(by[i, second]['correct'])) for i in ids)
    return dict(model=model, category=category or 'all', first=first, second=second,
                questions=len(ids), both_correct=counts[True, True], first_only=counts[True, False],
                second_only=counts[False, True], both_wrong=counts[False, False],
                difference_pp=100 * (counts[True, False] - counts[False, True]) / len(ids))


def json_disagreement(scores, model, policy):
    rows = [r for r in scores if (r['model'], r['format'], r['policy']) == (model, 'json', policy)]
    counts = Counter((bool(r['correct']), bool(r['official_pipeline_correct'])) for r in rows)
    return dict(model=model, policy=policy, questions=len(rows),
        both_correct=counts[True, True], strict_reader_only=counts[True, False],
        official_pipeline_only=counts[False, True], both_wrong=counts[False, False],
        strict_correct=sum(r['correct'] for r in rows),
        official_correct=sum(r['official_pipeline_correct'] for r in rows))


def validate_category_cells(scores, cells):
    for cell in cells:
        selected = [r for r in scores if (r['model'], r['format'], r['policy']) ==
                    (cell['model'], cell['format'], cell['policy'])
                    and (cell['category'] == 'all' or r['category'] == cell['category'])]
        actual = dict(count=len(selected), correct=sum(r['correct'] for r in selected),
            official_pipeline_correct=sum(r['official_pipeline_correct'] for r in selected),
            parse_valid=sum(r['parse_valid'] for r in selected),
            error_counts=dict(Counter(r['error_class'] for r in selected)))
        if any(cell[name] != value for name, value in actual.items()):
            raise ValueError(f'Category cell disagrees with raw native scores: {cell["category"]}')


def extended_examples(base, scores, items):
    choices = [dict(c, format='python') for c in base]
    used = {c['item_id'] for c in choices}
    key = lambda r: (len(json.dumps(items[r['item_id']]['native_entry']['question'])),
                     r['item_id'], r['model'], r['policy'])
    for tag, title, wanted in (
        ('json_strict_only', 'JSON: strict reader accepts a response rejected by the official parser', (True, False)),
        ('json_official_only', 'JSON: official pipeline accepts a response rejected by the strict reader', (False, True)),
    ):
        candidates = [r for r in scores if r['format'] == 'json' and r['item_id'] not in used
                      and (bool(r['correct']), bool(r['official_pipeline_correct'])) == wanted]
        if not candidates:
            raise ValueError(f'No saved example for {tag}')
        row = min(candidates, key=key)
        used.add(row['item_id'])
        choices.append(dict(tag=tag, title=title, model=row['model'], item_id=row['item_id'],
                            format='json', run_ids=[row['run_id']]))
    candidates = [r for r in scores if r['format'] == 'python' and r['policy'] == 'NPF'
                  and r['prefix_transition'] is None and r['item_id'] not in used]
    row = min(candidates, key=key)
    used.add(row['item_id'])
    choices.append(dict(tag='npf_fallback', title='NPF: no recognized prefix and full L2R fallback',
        model=row['model'], item_id=row['item_id'], format='python',
        run_ids=[f'test/{row["model"]}/{row["item_id"]}/python/{p}' for p in ('NPF', 'L2R')]))
    by = {(r['model'], r['item_id'], r['format'], r['policy']): r for r in scores}
    candidates = [i for i in items if i not in used
        and by['llada', i, 'python', 'CF']['correct'] and not by['llada', i, 'python', 'L2R']['correct']
        and not by['dream', i, 'python', 'CF']['correct'] and by['dream', i, 'python', 'L2R']['correct']]
    item_id = min(candidates, key=lambda i: (len(json.dumps(items[i]['native_entry']['question'])), i))
    choices.append(dict(tag='opposite_models', title='Same question: opposite CF/L2R outcomes across models',
        model='llada and dream', item_id=item_id, format='python',
        run_ids=[by[m, item_id, 'python', p]['run_id'] for m in ('llada', 'dream') for p in ('CF', 'L2R')]))
    return choices


def pinned_answers(src, provenance, items):
    """Read original answer sets after completion; verify their frozen file hashes."""
    environment = ROOT.parent / 'venvs/bfcl-eval-2026.3.23/lib'
    candidates = sorted(environment.glob('python*/site-packages/bfcl_eval'))
    if len(candidates) != 1:
        raise ValueError('Cannot locate the uniquely pinned BFCL answer snapshot')
    package = candidates[0]
    answers = {}
    for category in CATEGORIES:
        relative = f'data/possible_answer/BFCL_v4_{category}.json'
        path = package / relative
        src.external(path, provenance['data_sha256'][relative])
        raw = path.read_text()
        try:
            records = json.loads(raw)
            records = records if isinstance(records, list) else [records]
        except json.JSONDecodeError:
            records = [json.loads(line) for line in raw.splitlines() if line.strip()]
        answers.update({r['id']: r['ground_truth'] for r in records if r['id'] in items})
    if set(answers) != set(items):
        raise ValueError('Original answer sets do not cover the held-out questions')
    return answers


def scan_native(src, wanted, scores):
    """Keep compact rows for aggregate tables, full traces only for literal examples."""
    by = {r['run_id']: r for r in scores}
    compact, examples = [], {}
    for path in sorted((ROOT / 'results/bfcl_final/native_main_v1/traces').glob('*.jsonl')):
        src.path(str(path.relative_to(ROOT)))
        for line in path.open():
            if not line.strip():
                continue
            trace = json.loads(line)
            score = by[trace['run_id']]
            if any(trace[name] != score[name] for name in ('item_id', 'model', 'format', 'policy', 'category', 'seconds', 'eos_position')):
                raise ValueError('Native trace and score identities/timers differ')
            if trace['run_id'] in wanted:
                examples[trace['run_id']] = trace
            compact.append(dict(run_id=trace['run_id'], model=trace['model'], item_id=trace['item_id'],
                format=trace['format'], policy=trace['policy'], category=trace['category'],
                correct=score['correct'], seconds=trace['seconds'], prompt_tokens=trace['prompt_tokens'],
                eos_position=trace['eos_position'], first_eos_commit_step=trace.get('first_eos_commit_step'),
                forward_passes=trace['forward_passes'], output_canvas_tokens=trace['output_canvas_tokens'],
                generated_tokens=len(trace['output_ids']), prefix_transition=trace['prefix_transition'],
                meta={k: trace['meta'].get(k) for k in ('hostname', 'gpu_name', 'dtype', 'torch', 'transformers',
                    'cuda_runtime', 'model_revision', 'mask_token_id', 'end_token_ids')}))
    if set(examples) != wanted or len(compact) != len(by):
        raise ValueError('Incomplete native trace coverage in report diagnostics')
    return compact, examples


def controlled_example(src):
    # Deterministic post-evaluation illustration: first LLaDA two-hop DF error.
    candidates = []
    paths = sorted((ROOT / 'results/bfcl_final/main_v1/traces').glob('main-llada-*.jsonl'))
    for path in paths:
        for line in path.open():
            row = json.loads(line)
            if row['hop'] == 2 and row['order'] == 'DF' and not row['dependent_correct']:
                candidates.append((row['source_id'], row['input_layout'], row['output_layout']))
    source_id, input_layout, output_layout = min(candidates)
    items = [r for r in src.rows('results/bfcl_final/main_v1/items.jsonl') if r['source_id'] == source_id
             and r['input_layout'] == input_layout and r['output_layout'] == output_layout]
    if len(items) != 2 or {r['hop'] for r in items} != {1, 2}:
        raise ValueError('Controlled illustration lacks its matched one-hop control')
    selected, counts = [], defaultdict(Counter)
    for path in sorted((ROOT / 'results/bfcl_final/main_v1/traces').glob('*.jsonl')):
        for line in path.open():
            row = json.loads(line)
            model = row['meta']['model']
            key = (model, row['hop'], row['order'], row['input_layout'], row['output_layout'])
            counts[key]['count'] += 1
            for field in ('dependent_correct', 'symbol_correct', 'both_fields_correct', 'full_call_correct', 'parse_valid'):
                counts[key][field] += int(row[field])
            if row['source_id'] == source_id and row['input_layout'] == input_layout and row['output_layout'] == output_layout:
                selected.append(dict(row, model=model))
    assert len(selected) == 12
    source, = [r for r in src.rows('results/bfcl_final/main_v1/sources.jsonl') if r['source_id'] == source_id]
    return dict(source_id=source_id, input_layout=input_layout, output_layout=output_layout,
                items=sorted(items, key=lambda r: r['hop']), source=source,
                traces=sorted(selected, key=lambda r: (r['model'], r['hop'], r['order'])),
                recomputed_layout_counts=[dict(model=k[0], hop=k[1], order=k[2], input_layout=k[3],
                    output_layout=k[4], **value) for k, value in sorted(counts.items())])


def collect(src, controlled, native, scores, items, base_choices):
    provenance = src.json('results/bfcl_final/native_main_v1/source_provenance.json')
    validate_category_cells(scores, native['cells'])
    choices = extended_examples(base_choices, scores, items)
    compact, traces = scan_native(src, {rid for c in choices for rid in c['run_ids']}, scores)
    answers = pinned_answers(src, provenance, items)
    pairs = [paired_outcomes(scores, model, first, second, category)
             for model in ('llada', 'dream') for first, second in POLICY_PAIRS for category in (None, *CATEGORIES)]
    json_pairs = [json_disagreement(scores, model, policy)
                  for model, policy in [('llada', 'CF'), ('llada', 'L2R'), ('dream', 'CF'), ('dream', 'L2R'), ('qwen', 'AR')]]
    runtime = []
    npf = []
    early_eos = []
    for cell in native['cells']:
        if cell['category'] != 'all':
            continue
        sub = [r for r in compact if (r['model'], r['format'], r['policy']) == (cell['model'], cell['format'], cell['policy'])]
        seconds = np.array([r['seconds'] for r in sub])
        prompts = [r['prompt_tokens'] for r in sub]
        visible = [r['eos_position'] for r in sub]
        runtime.append(dict(model=cell['model'], format=cell['format'], policy=cell['policy'], questions=len(sub),
            mean_seconds=float(seconds.mean()), median_seconds=float(np.median(seconds)), p95_seconds=float(np.quantile(seconds, .95)),
            decode_hours=float(seconds.sum() / 3600), median_prompt_tokens=float(np.median(prompts)), max_prompt_tokens=max(prompts),
            median_visible_tokens=float(np.median(visible)), p95_visible_tokens=float(np.quantile(visible, .95)),
            max_visible_tokens=max(visible), near_boundary_ge368=sum(v >= 368 for v in visible),
            sum_forward_passes=sum(r['forward_passes'] or 0 for r in sub) if cell['model'] != 'qwen' else None))
        if cell['model'] != 'qwen':
            first = [r['first_eos_commit_step'] for r in sub]
            early_eos.append(dict(model=cell['model'], format=cell['format'], policy=cell['policy'],
                questions=len(sub), at_step_zero=sum(v == 0 for v in first),
                median_first_eos_commit_step=float(np.median(first)), min_first_eos_commit_step=min(first),
                max_first_eos_commit_step=max(first)))
        if cell['policy'] == 'NPF':
            for mode in ('transition', 'fallback'):
                group = [r for r in sub if bool(r['prefix_transition']) == (mode == 'transition')]
                npf.append(dict(model=cell['model'], subgroup=mode, questions=len(group),
                    correct=sum(r['correct'] for r in group), accuracy=sum(r['correct'] for r in group) / len(group) if group else None,
                    argument_spill=sum(bool(r['prefix_transition'] and r['prefix_transition']['argument_spill_characters']) for r in group),
                    median_prefix_tokens=float(np.median([r['prefix_transition']['prefix_tokens'] for r in group])) if mode == 'transition' and group else None,
                    max_prefix_tokens=max((r['prefix_transition']['prefix_tokens'] for r in group), default=None) if mode == 'transition' else None))
    workers = []
    for worker in native['workers']:
        attempts = worker['attempts']
        model = worker['contract']['model']
        workers.append(dict(model=model, shard=worker['contract']['shard'], completed=worker['completed'],
            attempts=len(attempts), summed_attempt_seconds=sum(a['seconds'] for a in attempts),
            hosts=','.join(sorted({a['host'] for a in attempts})),
            gpu_names=','.join(sorted({a.get('gpu_name', 'unknown') for a in attempts}))))
    catalog = []
    for item_id, item in sorted(items.items()):
        functions = item['eval_functions']
        catalog.append(dict(item_id=item_id, category=item['category'], source_group=item['source_group'],
            task=item['task'], candidate_functions=len(functions),
            required_arguments_across_candidates=sum(len(f['parameters'].get('required', [])) for f in functions),
            native_entry_sha256=item['native_entry_sha256']))
    controls = src.json('results/bfcl_final/calibration_v1/dev-gpu-summary.json')
    pilot = src.json('results/bfcl_final/stage1/gpu_pilot_summary.json')
    dev = src.json('results/bfcl_final/native_v2/dev_summary.json')
    stop = src.json('results/bfcl_final/native_main_v1/stop_token_audit.json')
    context = src.json('results/bfcl_final/native_main_v1/context_audit.json')
    for name in ('split_manifest.json', 'software_validation.json', 'completion_audit.json', 'native_question_audit.json'):
        src.path('results/bfcl_final/native_main_v1/' + name)
    context_counts = dict(catalog=len(context['profiles']), eligible=sum(p['eligible'] for p in context['profiles']))
    illustration = controlled_example(src)
    canonical = lambda rows: sorted(json.dumps(r, sort_keys=True) for r in rows)
    if canonical(illustration['recomputed_layout_counts']) != canonical(controlled['by_layout']):
        raise ValueError('Controlled layout table disagrees with frozen raw traces')
    detail = dict(scope='Source-backed expanded BFCL methods and descriptive diagnostics; no new confirmatory tests',
        source_provenance=provenance, context_counts=context_counts, stop_tokens=stop,
        native_category_cells=native['cells'], native_paired_tables=pairs, json_route_disagreements=json_pairs,
        runtime_and_lengths=runtime, first_eos_commit=early_eos, npf_subgroups=npf, workers=workers,
        question_catalog=catalog, calibration=controls, stage1=pilot, native_development=dev,
        controlled_example_source=illustration['source_id'], controlled_illustration=illustration,
        trace_environments=[dict(model=m, values={key: sorted({json.dumps(r['meta'][key], sort_keys=True)
            for r in compact if r['model'] == m}) for key in ('hostname', 'gpu_name', 'dtype', 'torch', 'transformers', 'cuda_runtime')})
            for m in ('llada', 'dream', 'qwen')],
        all_native_diffusion_forward_passes=sum(r['forward_passes'] or 0 for r in compact if r['model'] != 'qwen'),
        measured_native_decode_hours=sum(r['seconds'] for r in compact) / 3600,
        source_worker_hours=sum(r['summed_attempt_seconds'] for r in workers) / 3600)
    assert detail['all_native_diffusion_forward_passes'] == 768000
    return detail, choices, traces, answers


def tables_and_context(detail, controlled, native, table, interval_text):
    """Export unrounded numbers; render percentages/pp only at the Markdown boundary."""
    tables, context = {}, {}
    cells = detail['native_category_cells']
    category = [dict(model=c['model'], format=c['format'], policy=c['policy'], category=c['category'],
        questions=c['count'], correct=c['correct'], accuracy=c['correct']/c['count'],
        official_pipeline_correct=c['official_pipeline_correct'], official_pipeline_accuracy=c['official_pipeline_correct']/c['count'],
        parse_valid=c['parse_valid'], **{k: c['error_counts'].get(k, 0) for k in
            ('parse_error', 'wrong_function', 'wrong_call_count', 'argument_error')}) for c in cells]
    tables['native_by_category.csv'] = category
    context['native_category_python'] = table(['Model', 'Policy', 'simple_python /50', 'live_simple /50', 'live_multiple /100', 'Overall /200'],
        [[model, policy, *[f"{c['correct']}/{c['count']} ({100*c['correct']/c['count']:.1f}%)" for category_name in (*CATEGORIES, 'all')
            for c in cells if (c['model'], c['format'], c['policy'], c['category']) == (model, 'python', policy, category_name)]]
         for model in ('llada', 'dream', 'qwen') for policy in (('AR',) if model == 'qwen' else ('CF', 'L2R', 'NPF'))])
    tables['native_paired_outcomes.csv'] = detail['native_paired_tables']
    context['native_category_pairs'] = table(['Model', 'First − second', 'Category', 'Both correct', 'First only', 'Second only', 'Both wrong', 'Difference (pp)'],
        [[r['model'], r['first']+' − '+r['second'], r['category'], r['both_correct'], r['first_only'], r['second_only'], r['both_wrong'],
          f"{r['difference_pp']:+.1f}"] for r in detail['native_paired_tables']])
    tables['native_json_disagreements.csv'] = detail['json_route_disagreements']
    context['json_disagreements'] = table(['Model', 'Policy', 'Both correct', 'Strict only', 'Official only', 'Both wrong'],
        [[r['model'], r['policy'], r['both_correct'], r['strict_reader_only'], r['official_pipeline_only'], r['both_wrong']]
         for r in detail['json_route_disagreements']])
    context['json_category_accuracy'] = table(['Model', 'Policy', 'Category', 'Strict reader + AST', 'Official pipeline', 'Questions'],
        [[c['model'], c['policy'], c['category'], f"{100*c['accuracy']:.1f}%", f"{100*c['official_pipeline_accuracy']:.1f}%", c['questions']]
         for c in category if c['format'] == 'json'])
    context['native_arm_intervals'] = table(['Model', 'Format', 'Policy', 'Scoring route', 'Accuracy and 95% CI (%)'],
        [[r['model'], r['format'], r['policy'], 'official pipeline' if r['metric'] == 'official_pipeline_correct'
          else 'strict JSON + official AST' if r['format'] == 'json' else 'official Python',
          interval_text(r['estimate'], *r['ci95'], digits=1, signed=False)]
         for r in native['estimates'].values() if r['kind'] == 'accuracy'])
    context['native_secondary'] = table(['Model', 'Contrast', 'Policy/format', 'Scoring route', 'Difference and 95% CI (pp)'],
        [[r['model'], r['comparison'], r.get('policy', r.get('format', '')), r['metric'],
          interval_text(r['estimate'], *r['ci95'], digits=1)]
         for r in native['estimates'].values() if r['kind'] != 'accuracy' and not r['primary']])
    tables['native_secondary_contrasts.csv'] = [dict(model=r['model'], comparison=r['comparison'],
        policy=r.get('policy', ''), format=r.get('format', ''), metric=r['metric'], difference_pp=100*r['estimate'],
        ci95_lo_pp=100*r['ci95'][0], ci95_hi_pp=100*r['ci95'][1])
        for r in native['estimates'].values() if r['kind'] != 'accuracy' and not r['primary']]
    tables['native_runtime_lengths.csv'] = detail['runtime_and_lengths']
    context['runtime_table'] = table(['Model', 'Format', 'Policy', 'Mean s', 'Median s', 'P95 s', 'Summed decode h'],
        [[r['model'], r['format'], r['policy'], f"{r['mean_seconds']:.2f}", f"{r['median_seconds']:.2f}",
          f"{r['p95_seconds']:.2f}", f"{r['decode_hours']:.2f}"] for r in detail['runtime_and_lengths']])
    context['length_table'] = table(['Model', 'Format', 'Policy', 'Prompt median/max tokens', 'Visible median/P95/max tokens', 'Near boundary ≥368'],
        [[r['model'], r['format'], r['policy'], f"{r['median_prompt_tokens']:g}/{r['max_prompt_tokens']}",
          f"{r['median_visible_tokens']:g}/{r['p95_visible_tokens']:g}/{r['max_visible_tokens']}", r['near_boundary_ge368']]
         for r in detail['runtime_and_lengths']])
    tables['native_first_eos.csv'] = detail['first_eos_commit']
    context['first_eos'] = table(['Model', 'Format', 'Policy', 'EOS committed at step 0 /200', 'First EOS commit median [min,max]'],
        [[r['model'], r['format'], r['policy'], r['at_step_zero'],
          f"{r['median_first_eos_commit_step']:g} [{r['min_first_eos_commit_step']},{r['max_first_eos_commit_step']}]"
          ] for r in detail['first_eos_commit']])
    tables['native_npf_subgroups.csv'] = detail['npf_subgroups']
    context['npf_subgroups'] = table(['Model', 'Observed subgroup', 'Questions', 'Correct', 'Accuracy', 'Argument spill', 'Prefix tokens median/max'],
        [[r['model'], r['subgroup'], r['questions'], r['correct'], f"{100*r['accuracy']:.1f}%" if r['accuracy'] is not None else '—',
          r['argument_spill'], f"{r['median_prefix_tokens']:g}/{r['max_prefix_tokens']}" if r['median_prefix_tokens'] is not None else '—']
          for r in detail['npf_subgroups']])
    tables['native_workers.csv'] = detail['workers']
    context['workers_table'] = table(['Model', 'Shard', 'Completions', 'Attempts', 'Worker elapsed h', 'Host', 'GPU'],
        [[r['model'], r['shard'], r['completed'], r['attempts'], f"{r['summed_attempt_seconds']/3600:.2f}", r['hosts'], r['gpu_names']]
         for r in detail['workers']])
    tables['native_question_catalog.csv'] = detail['question_catalog']
    tables['controlled_layouts.csv'] = [dict(c, dependent_accuracy=c['dependent_correct']/c['count'],
        symbol_accuracy=c['symbol_correct']/c['count'], full_call_accuracy=c['full_call_correct']/c['count']) for c in controlled['by_layout']]
    context['controlled_layouts'] = table(['Model', 'Hop', 'Input order', 'Output order', 'PF', 'DF', 'CF'],
        [[model, hop, input_layout, output_layout,
          *[f"{c['dependent_correct']}/{c['count']} ({100*c['dependent_correct']/c['count']:.2f}%)"
            for policy in ('PF', 'DF', 'CF') for c in controlled['by_layout']
            if (c['model'], c['hop'], c['order'], c['input_layout'], c['output_layout']) ==
               (model, hop, policy, input_layout, output_layout)]]
         for model in ('llada', 'dream') for hop in (1, 2) for input_layout in ('orders_first', 'quotes_first')
         for output_layout in ('symbol_first', 'price_first')])
    context['calibration_table'] = table(['Rows', 'Model', 'Hop', 'PF correct /32', 'DF correct /32', 'CF correct /32'],
        [[size, model, hop, *[f"{c['price_correct']}/{c['count']}" for policy in ('PF', 'DF', 'CF')
            for c in detail['calibration']['by_size_hop_schedule']
            if (c['table_size'], c['model'], c['hop'], c['order']) == (size, model, hop, policy)]]
         for size in (16, 32, 64) for model in ('llada', 'dream') for hop in (1, 2)])
    dev = detail['native_development']['arms']
    context['dev_main_table'] = table(['Model', 'Policy', 'Dev correct /50', 'Main correct /200'],
        [[model, policy, f"{d['correct']}/50 ({100*d['correct']/50:.1f}%)", f"{c['correct']}/200 ({100*c['correct']/200:.1f}%)"]
         for model in ('llada', 'dream', 'qwen') for policy in (('AR',) if model == 'qwen' else ('CF', 'L2R', 'NPF'))
         for d in dev if (d['model'], d['format'], d['policy']) == (model, 'python', policy)
         for c in cells if (c['model'], c['format'], c['policy'], c['category']) == (model, 'python', policy, 'all')])
    context['clean_pool'] = table(['Category', 'Unexposed catalog questions', 'Source groups', 'Dev quota', 'Main quota'],
        [[c, detail['source_provenance']['clean_pool'][c]['questions'], detail['source_provenance']['clean_pool'][c]['groups'], d, t]
         for c, d, t in zip(CATEGORIES, (10, 10, 30), (50, 50, 100))])
    context['context_counts'] = f"{detail['context_counts']['eligible']}/{detail['context_counts']['catalog']}"
    context['decode_hours'] = f"{detail['measured_native_decode_hours']:.2f}"
    context['worker_hours'] = f"{detail['source_worker_hours']:.2f}"
    return context, tables


def example_packets(choices, items, scores, traces, answers):
    by = {r['run_id']: r for r in scores}
    return [dict(selection=c, original_request=items[c['item_id']]['native_entry']['question'],
        candidate_functions=items[c['item_id']]['eval_functions'],
        exact_formatted_messages=items[c['item_id']]['messages'][c.get('format', 'python')],
        original_accepted_answer_set=answers[c['item_id']],
        responses=[dict(run_id=rid, text=traces[rid]['text'], score=by[rid],
            first_eos_commit_step=traces[rid].get('first_eos_commit_step'),
            forward_passes=traces[rid]['forward_passes'], prompt_tokens=traces[rid]['prompt_tokens'])
            for rid in c['run_ids']]) for c in choices]


def render_examples(packets, illustration, fence, table):
    text = '''# Literal BFCL inputs, accepted answers and saved outputs

These eight native cases and one controlled case are **post-evaluation illustrations**,
not random samples, extra experiments or estimates of prevalence. The selection
rules are reproducible: the four original policy/error cases use the shortest original
question for each specified outcome; additional cases use the shortest unused question
for each JSON-parser disagreement direction, NPF fallback and opposite model outcomes.
Lexical question ID, model and policy break ties. See `selection` in
[bfcl_examples.json](bfcl_examples.json) for exact IDs and run IDs.

Each native response below is the **entire saved EOS-cropped text**, unchanged.
The actual formatted messages include the original function documentation; expand
them to inspect the complete model input. Original accepted answer sets can contain
several alternatives and optional-argument conventions. They are checker data, not a
single unique reference string. They were read for this report after all held-out
generation/scoring had finished; they were never supplied to the model.

Error classes are labels assigned by the frozen parser/checker adapter. An
`argument_error` label does not certify grammatical Python, and one error can hide
another. JSON labels use the strict-reader route while official-pipeline correctness
is reported separately. No first-call extraction, output repair or relabeling occurs.

'''
    for number, packet in enumerate(packets, 1):
        c = packet['selection']
        text += f'## {number}. {c["title"]}\n\n'
        text += f'Question `{c["item_id"]}`; format `{c.get("format", "python")}`.\n\n'
        text += 'Original request:\n\n' + fence(json.dumps(packet['original_request'], ensure_ascii=False, indent=2), 'json') + '\n\n'
        text += 'Candidate function signatures (the expanded input below contains all descriptions and parameter schemas):\n\n'
        signatures = []
        for function in packet['candidate_functions']:
            p = function['parameters']
            signatures.append(function['name'] + '(' + ', '.join(name + ': ' + value.get('type', 'unspecified')
                + ('' if name in p.get('required', []) else ' (optional)') for name, value in p['properties'].items()) + ')')
        text += fence('\n'.join(signatures)) + '\n\n'
        text += '<details>\n<summary>Exact formatted model input, including full function documentation</summary>\n\n'
        text += fence(json.dumps(packet['exact_formatted_messages'], ensure_ascii=False, indent=2), 'json') + '\n\n</details>\n\n'
        text += 'Original accepted answer set:\n\n' + fence(json.dumps(packet['original_accepted_answer_set'], ensure_ascii=False, indent=2), 'json') + '\n\n'
        for response in packet['responses']:
            score = response['score']
            text += f'**{score["model"]} / {score["policy"]}: {"correct" if score["correct"] else score["error_class"]}.** '
            text += f'Official-pipeline correctness: `{score["official_pipeline_correct"]}`. Run ID: `{response["run_id"]}`.\n\n'
            text += fence(response['text']) + '\n\n'
            text += (f'Visible tokens before EOS: {score["eos_position"]}; '
                f'forward passes: {response["forward_passes"] if response["forward_passes"] is not None else "cached AR reference"}; '
                f'checker subtype: `{score["error_type"] or "none"}`.\n\n')
            if score['policy'] == 'NPF':
                text += 'Recorded NPF transition (`null` means full L2R fallback):\n\n'
                text += fence(json.dumps(score['prefix_transition'], ensure_ascii=False, indent=2), 'json') + '\n\n'
        if c['tag'] == 'opposite_models':
            text += ('Both models see the same original task. This selected case makes the aggregate model dependence concrete; '
                     'it is not an independent estimate of an interaction between models.\n\n')
        if c['tag'].startswith('json_'):
            text += ('The generated text is identical for the two scoring routes. The disagreement demonstrates parser/checker '
                     'sensitivity on this response; it does not, by itself, identify the cause of every route disagreement.\n\n')
    text += '## 9. Controlled two-hop error and its matched one-hop control\n\n'
    text += ('Select the lexicographically first LLaDA two-hop DF failure by source ID, input layout and output layout. '
             'The complete prompts below retain all 32 records per table; neither the distractors nor the query are rewritten. '
             'The same source/hop/layout is shown for both models and all three schedules.\n\n')
    text += f'Source `{illustration["source_id"]}`; input `{illustration["input_layout"]}`; output `{illustration["output_layout"]}`.\n\n'
    for item in illustration['items']:
        text += f'### {item["hop"]}-hop prompt\n\n'
        text += '<details>\n<summary>Complete controlled input</summary>\n\n' + fence(item['prompt']) + '\n\n</details>\n\n'
        text += 'Gold arguments:\n\n' + fence(json.dumps(item['gold'], ensure_ascii=False, indent=2), 'json') + '\n\n'
        for row in illustration['traces']:
            if row['hop'] != item['hop']:
                continue
            text += f'**{row["model"]} / {row["order"]}: dependent price {"correct" if row["dependent_correct"] else "wrong"}.** '
            text += f'Run `{row["run_id"]}`.\n\n' + fence(row['text']) + '\n\n'
            text += table(['Commit step (0-based)', 'Field', 'Token', 'Probability'],
                [[s['step'], s['field'], '`'+s['token']+'`', f"{s['prob']:.6f}"] for s in row['steps']]) + '\n\n'
    return text
