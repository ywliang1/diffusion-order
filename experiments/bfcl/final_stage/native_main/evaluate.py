"""Score only a complete held-out grid with the pinned native BFCL pipelines."""
from importlib import metadata
import json

from .common import CATEGORIES, MODELS, OUT, rows, save, sha
from .prepare import verify


def check_environment():
    verify()
    provenance = json.loads((OUT/'source_provenance.json').read_text())
    dist = metadata.distribution('bfcl-eval')
    if dist.version != provenance['bfcl_version']:
        raise RuntimeError('BFCL evaluation version changed')
    package = dist.locate_file('bfcl_eval')
    for name, expected in provenance['package_python_sha256'].items():
        if sha(package/name) != expected: raise RuntimeError(f'BFCL source changed: {name}')
    for category in CATEGORIES:
        for name in (f'data/BFCL_v4_{category}.json', f'data/possible_answer/BFCL_v4_{category}.json'):
            if sha(package/name) != provenance['data_sha256'][name]:
                raise RuntimeError(f'BFCL data changed: {name}')
    return package


def score():
    from .run import validate_trace
    from experiments.bfcl.final_stage.native_v2.score import score_text
    from experiments.bfcl.final_stage.native_v2.reference import annotation_defects
    package = check_environment()
    # Require all arms before opening held-out answer contents or computing metrics.
    found = []
    for model in MODELS:
        records = validate_trace('test', model, require_complete=True)
        assert len(records) == (400 if model == 'qwen' else 1000)
        found.extend(records)
    data = {r['id']: r for r in rows(OUT/'test.jsonl')}
    answers = {}
    for category in CATEGORIES:
        for r in rows(package/'data/possible_answer'/f'BFCL_v4_{category}.json'):
            if r['id'] in data: answers[r['id']] = r['ground_truth']
    if set(answers) != set(data): raise RuntimeError('Incomplete native answer coverage')
    result = []
    for r in found:
        item = data[r['item_id']]
        value = score_text(item, answers[r['item_id']], r['text'], r['format'])
        result.append(dict(run_id=r['run_id'], model=r['model'], item_id=r['item_id'],
            source_group=r['source_group'], category=r['category'], format=r['format'], policy=r['policy'],
            eos_found=r['eos_found'], eos_position=r['eos_position'],
            prefix_transition=r.get('prefix_transition'), seconds=r['seconds'], **value))
    assert len(result) == len({r['run_id'] for r in result}) == 2400
    defects = {i: annotation_defects(answers[i], data[i]['eval_functions']) for i in sorted(data)}
    save('main_scores.jsonl', result, True)
    save('main_quality_notes.json', dict(all_native_questions_retained=True,
        original_answers_unmodified=True, denominator_per_arm=200,
        annotation_defects={i: d for i, d in defects.items() if d},
        annotation_audit_scope='empty accepted option lists at top-level argument keys; not a complete label-quality audit',
        json_scoring='strict complete JSON reader + unchanged official AST; unmodified official pipeline also saved',
        scores_sha256=sha(OUT/'main_scores.jsonl')))
    print('Scored all 2400 original native BFCL held-out completions')


if __name__ == '__main__':
    score()
    from .analyze import analyze
    analyze()
