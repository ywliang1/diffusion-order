from argparse import Namespace
from copy import deepcopy
import json
import string

import pytest

from experiments.bfcl.final_stage.calibration import prepare, run
from experiments.bfcl.final_stage.calibration.analyze import candidate_sizes


def symbol_pool():
    return ['AA' + a + b for a in string.ascii_uppercase for b in string.ascii_uppercase][:256]


def test_new_sources_and_evidence_positions_cover_each_table():
    for size in prepare.SIZES:
        sources = [prepare.make_source(size, i, symbol_pool()) for i in range(8)]
        anchors = {s['target_anchor_index'] for s in sources}
        quotes = {s['target_quote_index'] for s in sources}
        assert len(anchors) == 8 and quotes == anchors and {0, size - 1} <= anchors
        for s in sources:
            assert len(s['state']['orders']) == len(s['state']['stocks']) == size
            assert s['source_id'].startswith('cal1-dev-')
            target = str(s['target_order_id'])
            assert s['anchor_order'][s['target_anchor_index']] == target
            assert s['quote_order'][s['target_quote_index']] == prepare.gold(s)['symbol']
            assert s == prepare.make_source(size, int(s['source_id'].split('-s')[-1]), symbol_pool())


def test_larger_matched_controls_keep_gold_and_avoid_direct_historical_leak():
    s = prepare.make_source(64, 7, symbol_pool())
    g = prepare.gold(s)
    assert s['state']['orders'][str(s['target_order_id'])]['price'] != g['price']
    for out in ('symbol_first', 'price_first'):
        for inp in ('orders_first', 'quotes_first'):
            pair = [prepare.item(s, hop, out, inp) for hop in (2, 1)]
            assert pair[0]['gold'] == pair[1]['gold'] == g
            assert all(r['prompt'].count(str(g['price'])) == 1 for r in pair)


def test_difficulty_rule_ignores_schedule_ordering_and_rejects_ceiling_floor():
    grouped = [dict(model=m, table_size=n, hop=h, order=o, count=100,
                    correct=(100 if n == 16 else 90 if h == 1 else 50 if n == 32 else 0))
               for m in ('llada', 'dream') for n in prepare.SIZES for h in (1, 2) for o in ('PF', 'DF', 'CF')]
    assert candidate_sizes(grouped) == [32]
    changed = deepcopy(grouped)
    for r in changed:
        if r['table_size'] == 32 and r['hop'] == 2:
            r['correct'] = {'PF': 20, 'DF': 80, 'CF': 50}[r['order']]
    assert candidate_sizes(changed) == [32]


def test_failed_model_load_is_saved_as_failed_not_complete(monkeypatch, tmp_path):
    import dlm.models
    monkeypatch.setattr(run, 'OUT', tmp_path)
    (tmp_path / 'freeze.json').write_text('{}')
    monkeypatch.setattr(run, 'preflight', lambda a: None)
    monkeypatch.setattr(run, 'records', lambda model, trace: ([], {'new-run': None}))
    def fail(*args):
        raise RuntimeError('deliberate model load failure')
    monkeypatch.setattr(dlm.models, 'load', fail)
    args = Namespace(mode='run', model='llada', gpu=0, trace='test', expect_gpu='', check=False)
    with pytest.raises(RuntimeError, match='deliberate'):
        run.run(args)
    saved = json.loads((tmp_path / 'traces/test-llada.state.json').read_text())
    assert saved['status'] == 'interrupted_or_failed' and saved['completed_rows'] == 0


def test_complete_resume_does_not_reload_weights_and_repairs_completion_state(monkeypatch, tmp_path):
    import dlm.models
    monkeypatch.setattr(run, 'OUT', tmp_path)
    (tmp_path / 'freeze.json').write_text('{}')
    monkeypatch.setattr(run, 'preflight', lambda a: None)
    monkeypatch.setattr(run, 'records', lambda model, trace: ([{'run_id': 'done'}], {'done': None}))
    def unexpected(*args):
        raise AssertionError('weights should not be loaded')
    monkeypatch.setattr(dlm.models, 'load', unexpected)
    args = Namespace(mode='run', model='llada', gpu=0, trace='test', expect_gpu='', check=False)
    (tmp_path / 'traces').mkdir()
    state = tmp_path / 'traces/test-llada.state.json'
    settings = {k: v for k, v in vars(args).items() if k not in ('mode', 'check')}
    contract = dict(settings=settings, freeze_sha256=prepare.sha(tmp_path / 'freeze.json'), expected_rows=1)
    state.write_text(json.dumps(dict(status='running', contract=contract, total_seconds=12)))
    run.run(args)
    assert json.loads(state.read_text())['status'] == 'complete'
    assert json.loads(state.read_text())['completed_rows'] == 1
