"""Official native BFCL scoring, no inherited repairs or gold scaffolds."""
import argparse
import json
import re

from .common import MODELS, OUT, rows, save, sha

CHECK_MODEL = 'qwen3-8b'  # Official prompting config; preserves dots in names for all evaluated models.
PARSE_ERRORS = (SyntaxError, ValueError, TypeError, KeyError, IndexError, AttributeError, AssertionError)


def json_calls(text):
    """Parse complete JSON or one complete fenced block; preserve nested structures."""
    source = text.strip()
    fence = re.fullmatch(r'```(?:json)?\s*\n?(.*?)\n?```', source, re.DOTALL | re.IGNORECASE)
    if fence: source = fence[1]
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result: raise ValueError(f'Duplicate JSON key: {key}')
            result[key] = value
        return result
    def bad_constant(value): raise ValueError(f'Non-JSON numeric constant: {value}')
    payload = json.loads(source, object_pairs_hook=unique, parse_constant=bad_constant)
    if not isinstance(payload, list): raise ValueError('Expected a JSON list of calls')
    result = []
    for call in payload:
        if not isinstance(call, dict) or not isinstance(call.get('function'), str) or not isinstance(call.get('parameters'), dict):
            raise ValueError('Expected function string and parameters object')
        result.append({call['function']: call['parameters']})
    return result


def score_text(item, ground_truth, text, fmt):
    from bfcl_eval.constants.enums import Language, ReturnFormat
    from bfcl_eval.constants.model_config import MODEL_CONFIG_MAPPING
    from bfcl_eval.eval_checker.ast_eval.ast_checker import ast_checker
    from bfcl_eval.model_handler.utils import default_decode_ast_prompting
    assert not MODEL_CONFIG_MAPPING[CHECK_MODEL].underscore_to_dot
    parser_format = ReturnFormat.PYTHON if fmt == 'python' else ReturnFormat.JSON
    official = None
    if fmt == 'json':
        try:
            original = default_decode_ast_prompting(text, parser_format)
        except PARSE_ERRORS:
            official = False
        else:
            if isinstance(original, list) and all(isinstance(x, dict) and len(x) == 1 and
                    all(isinstance(v, dict) for v in x.values()) for x in original):
                official = bool(ast_checker(item['eval_functions'], original, ground_truth,
                    Language.PYTHON, item['category'], CHECK_MODEL)['valid'])
            else: official = False
    try:
        if not text.strip(): raise ValueError('Empty generated response')
        decoded = json_calls(text) if fmt == 'json' else default_decode_ast_prompting(text, parser_format)
        if not isinstance(decoded, list) or not all(isinstance(call, dict) and len(call) == 1
                and all(isinstance(args, dict) for args in call.values()) for call in decoded):
            raise ValueError('Decoded output is not a list of single-function argument dictionaries')
    except PARSE_ERRORS as exc:
        return dict(correct=False, parse_valid=False, error_class='parse_error',
                    error_type=type(exc).__name__, parse_error=str(exc)[:300], call_count=None,
                    official_pipeline_correct=bool(official), parser='strict_json' if fmt == 'json' else 'official_python')
    # Checker exceptions propagate. They are harness failures, never argument errors.
    checked = ast_checker(item['eval_functions'], decoded, ground_truth, Language.PYTHON, item['category'], CHECK_MODEL)
    kind = checked.get('error_type', '')
    label = ('correct' if checked['valid'] else 'wrong_function' if 'wrong_func_name' in kind
             else 'wrong_call_count' if 'wrong_count' in kind else 'argument_error')
    return dict(correct=bool(checked['valid']), parse_valid=True, error_class=label,
                error_type=kind, call_count=len(decoded), parser='strict_json' if fmt == 'json' else 'official_python',
                official_pipeline_correct=bool(checked['valid']) if official is None else official)


def main(split):
    if split != 'dev': raise RuntimeError('Native main is not frozen/enabled; complete the dev pilot first')
    from .run import validate_trace, verify
    verify()
    data = {r['id']: r for r in rows(OUT / 'dev.jsonl')}
    answers = {r['id']: r['ground_truth'] for r in rows(OUT / 'dev_answers.jsonl')}
    result = []
    for model in MODELS:
        found = validate_trace(split, model, require_complete=True)
        for r in found:
            scored = score_text(data[r['item_id']], answers[r['item_id']], r['text'], r['format'])
            result.append(dict(run_id=r['run_id'], model=model, item_id=r['item_id'],
                source_group=r['source_group'], category=r['category'], format=r['format'], policy=r['policy'],
                eos_found=r['eos_found'], prefix_transition=r.get('prefix_transition'),
                **scored))
    save('dev_scores.jsonl', result, True)
    summary = []
    for model in MODELS:
        for fmt in ('python', 'json'):
            for policy in (('AR',) if model == 'qwen' else (('CF', 'L2R', 'NPF') if fmt == 'python' else ('CF', 'L2R'))):
                subset = [r for r in result if (r['model'], r['format'], r['policy']) == (model, fmt, policy)]
                assert len(subset) == 50
                summary.append(dict(model=model, format=fmt, policy=policy, count=len(subset),
                    correct=sum(r['correct'] for r in subset), parse_valid=sum(r['parse_valid'] for r in subset),
                    official_pipeline_correct=sum(r['official_pipeline_correct'] for r in subset),
                    eos_found=sum(r['eos_found'] for r in subset)))
    save('dev_summary.json', dict(scope='native BFCL development only; no held-out inference', scores_sha256=sha(OUT/'dev_scores.jsonl'), arms=summary))
    print(json.dumps(summary, indent=2))


def validate_scorer():
    from copy import deepcopy
    from unittest.mock import patch
    function = dict(name='calendar.find', description='Scorer unit fixture, not a benchmark question.',
        parameters=dict(type='dict', properties=dict(city=dict(type='string'), limit=dict(type='integer'),
            active=dict(type='boolean'), tags=dict(type='array', items=dict(type='string'))),
            required=['city', 'limit', 'active']))
    item = dict(category='simple_python', eval_functions=[function])
    gold = [{'calendar.find': dict(city=['Boston', 'Cambridge'], limit=[2], active=[True], tags=['', ['x', 'y']])}]
    cases = []
    for fmt in ('python', 'json'):
        def text(name='calendar.find', params=None, count=1):
            values = dict(city='Boston', limit=2, active=True) if params is None else params
            if fmt == 'json': return json.dumps([dict(function=name, parameters=values)] * count)
            call = name + '(' + ', '.join(f'{k}={v!r}' for k, v in values.items()) + ')'
            return '[' + ', '.join([call] * count) + ']'
        examples = [
            ('gold_optional_omitted', text(), True, 'correct'),
            ('alternative_ground_truth', text(params=dict(city='Cambridge', limit=2, active=True)), True, 'correct'),
            ('optional_supplied', text(params=dict(city='Boston', limit=2, active=True, tags=['x', 'y'])), True, 'correct'),
            ('wrong_name_no_dot_repair', text(name='calendar_find'), False, 'wrong_function'),
            ('wrong_value', text(params=dict(city='Boston', limit=3, active=True)), False, 'argument_error'),
            ('missing_required', text(params=dict(limit=2, active=True)), False, 'argument_error'),
            ('unexpected_argument', text(params=dict(city='Boston', limit=2, active=True, extra=1)), False, 'argument_error'),
            ('wrong_boolean_type', text(params=dict(city='Boston', limit=2, active=1)), False, 'argument_error'),
            ('wrong_count', text(count=2), False, 'wrong_call_count'),
            ('empty_list', '[]', False, 'wrong_call_count'),
            ('empty_response', '', False, 'parse_error'),
            ('malformed_response', '[!!!]', False, 'parse_error'),
        ]
        for name, value, correct, label in examples:
            result = score_text(item, gold, value, fmt)
            assert result['correct'] == correct and result['error_class'] == label, (fmt, name, result)
            cases.append(dict(format=fmt, case=name, passed=True))
        multiple = deepcopy(item)
        multiple['category'] = 'live_multiple'
        multiple['eval_functions'].append(dict(function, name='calendar.other'))
        assert score_text(multiple, gold, text(), fmt)['correct']
        assert not score_text(multiple, gold, text(name='calendar.other'), fmt)['correct']
        cases.append(dict(format=fmt, case='multiple_function_selection', passed=True))
        with patch('bfcl_eval.eval_checker.ast_eval.ast_checker.ast_checker', side_effect=RuntimeError('unit checker failure')):
            try: score_text(item, gold, text(), fmt)
            except RuntimeError: pass
            else: raise AssertionError('Checker exceptions must propagate')
        cases.append(dict(format=fmt, case='checker_exception_propagates', passed=True))
    nested = dict(category='simple_python', eval_functions=[dict(name='shop.order', description='Nested scorer unit fixture.',
        parameters=dict(type='dict', required=['items'], properties=dict(items=dict(type='array', items=dict(type='dict',
        properties=dict(item_id=dict(type='string'), quantity=dict(type='integer')))))))])
    nested_gold = [{'shop.order': {'items': [[{'item_id': ['burger'], 'quantity': [2]}]]}}]
    for fmt, text in [('python', "[shop.order(items=[{'item_id': 'burger', 'quantity': 2}])]"),
                      ('json', '[{"function":"shop.order","parameters":{"items":[{"item_id":"burger","quantity":2}]}}]')]:
        result = score_text(nested, nested_gold, text, fmt)
        assert result['correct'], result
        if fmt == 'json': assert not result['official_pipeline_correct'], 'Pinned nested-JSON parser issue changed; review provenance'
        cases.append(dict(format=fmt, case='nested_array_of_dicts', passed=True,
                          official_pipeline_correct=result['official_pipeline_correct']))
    save('scorer_validation_final.json', dict(all_passed=True, checks=cases,
         scope='software fixtures only; not BFCL model results', score_source_sha256=sha(__file__)))
    print('Official scorer adapter checks passed:', len(cases))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--split', default='dev', choices=['dev', 'test'])
    parser.add_argument('--validate', action='store_true')
    a = parser.parse_args()
    validate_scorer() if a.validate else main(a.split)
