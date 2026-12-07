"""Require the complete new grid, check official scores, summarize calibration."""
import argparse
import json

from .prepare import OUT, SIZES
from .run import records, verify


def candidate_sizes(grouped):
    candidates = []
    for size in SIZES:
        accuracies = {}
        for model in ('llada', 'dream'):
            for hop in (1, 2):
                cells = [r for r in grouped if r['model'] == model and r['table_size'] == size and r['hop'] == hop]
                accuracies[model, hop] = sum(r['correct'] for r in cells) / sum(r['count'] for r in cells)
        if (all(accuracies[m, 1] >= .8 and accuracies[m, 2] >= .2 for m in ('llada', 'dream'))
                and any(accuracies[m, 2] <= .95 for m in ('llada', 'dream'))):
            candidates.append(size)
    return candidates


def analyze(trace):
    from bfcl_eval.eval_checker.ast_eval.ast_checker import ast_checker
    from bfcl_eval.constants.enums import Language, ReturnFormat
    from bfcl_eval.model_handler.utils import default_decode_ast_prompting
    frozen = verify()
    docs = json.loads((OUT / 'schemas.json').read_text())
    grouped, details = [], {}
    for model in ('llada', 'dream'):
        found, expected = records(model, trace)
        if len(found) != len(expected) or len(found) != 576: raise RuntimeError(f'Incomplete {model} grid')
        state = json.loads((OUT / 'traces' / f'{trace}-{model}.state.json').read_text())
        assert state['status'] == 'complete' and state['completed_rows'] == 576
        for r in found:
            # Parse failures are errors; do not attempt output repairs.
            if not r['parse_valid']:
                assert not r['full_call_correct']
                continue
            decoded = default_decode_ast_prompting('[' + r['text'] + ']', ReturnFormat.PYTHON)
            target = [{'place_order': {k: [v] for k, v in r['gold'].items()}}]
            checked = ast_checker([docs['place_order']], decoded, target, Language.PYTHON, 'simple_python', 'qwen3-8b')
            if checked['valid'] != r['full_call_correct']:
                raise RuntimeError(f'Official checker disagrees: {r["run_id"]}: {checked}')
        for size in SIZES:
            for hop in (1, 2):
                for order in ('PF', 'DF', 'CF'):
                    cell = [r for r in found if (r['table_size'], r['hop'], r['order']) == (size, hop, order)]
                    assert len(cell) == 32 and len({r['source_id'] for r in cell}) == 8
                    grouped.append(dict(model=model, table_size=size, hop=hop, order=order, count=len(cell),
                        independent_sources=8, correct=sum(r['full_call_correct'] for r in cell),
                        symbol_correct=sum(r['symbol_correct'] for r in cell),
                        price_correct=sum(r['dependent_correct'] for r in cell),
                        parse_failures=sum(not r['parse_valid'] for r in cell)))
        details[model] = dict(count=len(found), official_checker_agrees=True,
            total_seconds=state['total_seconds'], decode_seconds=sum(r['seconds'] for r in found),
            gpu_names=sorted({r['meta']['gpu_name'] for r in found}),
            errors=[{k: r[k] for k in ('run_id', 'source_id', 'hop', 'order', 'gold', 'predicted', 'text')}
                    for r in found if not r['full_call_correct']])
    candidates = candidate_sizes(grouped)
    result = dict(scope='development calibration only; no main-study freeze', freeze=frozen,
                  models=details, by_size_hop_schedule=grouped, candidate_sizes=candidates,
                  suggested_size=min(candidates) if candidates else None,
                  interpretation='Difficulty heuristic ignores schedule ordering; no inferential hypothesis test.')
    path = OUT / f'{trace}-summary.json'
    if path.exists() and json.loads(path.read_text()) != result: raise RuntimeError('Existing summary differs')
    path.write_text(json.dumps(result, indent=2) + '\n')
    print('Wrote', path)
    print('Diagnostic candidate sizes:', candidates, '; suggested:', result['suggested_size'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--trace', default='dev-gpu')
    analyze(parser.parse_args().trace)
