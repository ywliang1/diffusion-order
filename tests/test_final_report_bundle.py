import numpy as np
import pytest

from experiments.final_report_bundle import Sources, example_choices, fence, h_copy, local_links, paired_errors, position_effect
from experiments.final_report_bfcl import json_disagreement, paired_outcomes, validate_category_cells


def test_archived_bfcl_is_rejected_as_current_evidence():
    with pytest.raises(ValueError, match='Archived BFCL'):
        Sources().path('results/bfcl/scores/test-orig-dream.jsonl')


def test_h_copy_uses_the_actual_dependent_role_and_all_wrong_denominator():
    first = dict(hop=2, order='DF', dependent_correct=False, roles={'A': 'dependent', 'B': 'prerequisite'},
                 fields={'A': {'pred_raw': ' x '}}, target={'H': 'x'})
    second = dict(hop=2, order='DF', dependent_correct=False, roles={'A': 'prerequisite', 'B': 'dependent'},
                  fields={'B': {'pred_raw': 'z'}}, target={'H': 'x'})
    correct = dict(first, dependent_correct=True)
    control = dict(first, hop=1)
    other_order = dict(first, order='PF')
    r = h_copy([first, second, correct, control, other_order])
    assert r == dict(matches=1, wrong_dependent=2, share=.5, total_two_hop_df=3)


def test_position_sensitivity_adjusts_the_unbalanced_retained_design():
    rows = []
    for direction in ('a', 'b'):
        for layout in ('ab', 'ba'):
            roles = {'A': 'prerequisite' if direction == 'a' else 'dependent',
                     'B': 'dependent' if direction == 'a' else 'prerequisite'}
            positions = {'A': 'left' if layout == 'ab' else 'right',
                         'B': 'right' if layout == 'ab' else 'left'}
            ranks = {f: .5 + .2*(.5 if roles[f] == 'dependent' else -.5)
                     + .1*(.5 if positions[f] == 'right' else -.5) + .05*(.5 if f == 'B' else -.5)
                     for f in ('A', 'B')}
            rows.append(dict(hop=2, order='CF', source_id=0, direction=direction, layout=layout,
                             roles=roles, position=positions, ranks=ranks))
    all_cells, retained = position_effect(rows), position_effect(rows, exclude=True)
    assert np.isclose(all_cells['raw_right_minus_left']['mean'], .1)
    assert np.isclose(retained['role_field_adjusted']['mean'], .1)
    assert not np.isclose(retained['raw_right_minus_left']['mean'], .1)
    assert retained['n_traces'] == 3 and retained['n_sources'] == 1


def test_paired_error_transitions_do_not_use_marginal_error_differences():
    def row(item, policy, correct, label):
        return dict(model='llada', item_id=item, format='python', policy=policy, correct=correct, error_class=label)
    scores = [row('a', 'CF', True, 'correct'), row('a', 'L2R', False, 'wrong_call_count'),
              row('b', 'CF', False, 'argument_error'), row('b', 'L2R', True, 'correct'),
              row('c', 'CF', False, 'argument_error'), row('c', 'L2R', False, 'parse_error')]
    r = paired_errors(scores, 'llada', 'CF', 'L2R')
    assert r['wins'] == r['losses'] == 1
    assert r['error_class_in_first_wins'] == {'wrong_call_count': 1}
    assert r['error_class_in_first_losses'] == {'argument_error': 1}


def test_literal_response_fences_preserve_embedded_markdown():
    text = '```python\n[f(x=1)]\n```'
    rendered = fence(text)
    assert rendered.startswith('````text\n') and text in rendered
    assert rendered.endswith('````')


def test_local_link_checks_ignore_literal_examples_and_reject_missing_targets(tmp_path):
    doc = tmp_path / 'report.md'
    (tmp_path / 'present.json').write_text('{}')
    text = '[data](present.json)\n```text\n[literal](missing.json)\n```\n[web](https://example.org)'
    assert local_links(text, doc) == ['present.json']
    with pytest.raises(ValueError, match='Broken link'):
        local_links('[missing](missing.json)', doc)


def test_examples_cover_npf_improvement_and_regression_with_distinct_native_questions():
    items = {str(i): dict(native_entry=dict(question='x' * (i + 1))) for i in range(5)}
    scores = []
    for m in ('llada', 'dream'):
        for i in items:
            for p in ('CF', 'L2R', 'NPF'):
                scores.append(dict(model=m, item_id=i, format='python', policy=p, run_id=f'{m}/{i}/{p}',
                                   correct=False, error_class='argument_error'))
    by = {(r['model'], r['item_id'], r['policy']): r for r in scores}
    for i in ('0', '4'):
        by['llada', i, 'CF']['correct'] = True
        by['llada', i, 'L2R']['error_class'] = 'wrong_call_count'
    by['dream', '1', 'L2R']['correct'] = True
    by['dream', '2', 'NPF']['correct'] = True
    by['dream', '2', 'CF']['error_class'] = 'parse_error'
    by['llada', '3', 'CF']['correct'] = True
    by['llada', '3', 'NPF']['error_class'] = 'wrong_function'
    chosen = example_choices(scores, items)
    assert [r['item_id'] for r in chosen] == ['0', '1', '2', '3']
    assert {r['tag'] for r in chosen} >= {'npf_improvement', 'npf_regression'}
    assert len({rid for r in chosen for rid in r['run_ids']}) == 8


def test_paired_contingencies_retain_ties_and_category_denominators():
    rows = []
    for item, category, first, second in [('a', 'simple_python', True, True),
            ('b', 'simple_python', True, False), ('c', 'live_simple', False, True),
            ('d', 'live_simple', False, False)]:
        for policy, correct in [('CF', first), ('L2R', second)]:
            rows.append(dict(item_id=item, category=category, model='dream', format='python',
                             policy=policy, correct=correct))
    full = paired_outcomes(rows, 'dream', 'CF', 'L2R')
    assert full['questions'] == 4
    assert [full[k] for k in ('both_correct', 'first_only', 'second_only', 'both_wrong')] == [1, 1, 1, 1]
    assert full['difference_pp'] == 0
    sub = paired_outcomes(rows, 'dream', 'CF', 'L2R', 'simple_python')
    assert sub['questions'] == 2 and sub['difference_pp'] == 50
    with pytest.raises(ValueError, match='identical question sets'):
        paired_outcomes(rows[:-1], 'dream', 'CF', 'L2R')


def test_json_disagreement_keeps_both_non_nested_acceptance_directions():
    rows = [dict(model='llada', format='json', policy='CF', correct=a, official_pipeline_correct=b)
            for a, b in [(True, True), (True, False), (False, True), (False, False)]]
    result = json_disagreement(rows, 'llada', 'CF')
    assert result['questions'] == 4
    assert result['strict_reader_only'] == result['official_pipeline_only'] == 1
    assert result['strict_correct'] == result['official_correct'] == 2


def test_original_answer_file_must_match_the_frozen_hash(tmp_path):
    import hashlib
    path = tmp_path / 'answers.json'
    path.write_text('{"id":"example","ground_truth":[]}')
    expected = hashlib.sha256(path.read_bytes()).hexdigest()
    sources = Sources()
    assert sources.external(path, expected) == path
    assert sources.external_hashes[str(path)] == expected
    path.write_text('{"changed":true}')
    with pytest.raises(ValueError, match='frozen BFCL snapshot'):
        sources.external(path, expected)


def test_category_tables_are_checked_against_raw_scores_not_only_overall_accuracy():
    row = dict(model='llada', format='python', policy='CF', category='simple_python',
               correct=True, official_pipeline_correct=True, parse_valid=True, error_class='correct')
    cell = dict(model='llada', format='python', policy='CF', category='simple_python',
                count=1, correct=1, official_pipeline_correct=1, parse_valid=1, error_counts={'correct': 1})
    validate_category_cells([row], [cell])
    with pytest.raises(ValueError, match='raw native scores'):
        validate_category_cells([row], [dict(cell, correct=0)])
