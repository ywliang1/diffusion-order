from copy import deepcopy

from experiments.bfcl.final_stage.stage1 import gold, item, make_source
from experiments.bfcl.final_stage.stage1_run import score_fields


def test_matched_hops_keep_answers_and_single_occurrence():
    s = make_source(4, 0)
    g = gold(s)
    for layout in ('symbol_first', 'price_first'):
        for inp in ('orders_first', 'quotes_first'):
            two, one = [item(s, hop, layout, inp) for hop in (2, 1)]
            assert two['gold'] == one['gold'] == g
            assert two['prompt'].count(str(g['price'])) == one['prompt'].count(str(g['price'])) == 1
            assert two['known_field_tokens'] == one['known_field_tokens'] == {'symbol': 2, 'price': 6}
            assert 'historical_price' in two['prompt'] and 'current_price' in one['prompt']
            assert two['prompt'] != one['prompt']


def test_price_depends_on_quote_not_order_history():
    s = make_source(4, 1)
    g = gold(s)
    historical = s['state']['orders'][str(s['target_order_id'])]['price']
    assert historical != g['price']
    modified = deepcopy(s)
    modified['state']['stocks'][g['symbol']]['price'] += .01
    assert gold(modified)['symbol'] == g['symbol']
    assert gold(modified)['price'] != g['price']
    modified = deepcopy(s)
    modified['state']['orders'][str(s['target_order_id'])]['price'] += 1
    assert gold(modified) == g


def test_sources_deterministic_and_new_values_vary():
    assert make_source(8, 3) == make_source(8, 3)
    sources = [make_source(n, i) for n in (4, 8) for i in range(4)]
    assert len({gold(s)['price'] for s in sources}) == 8
    assert len({s['source_id'] for s in sources}) == 8


def test_numeric_and_parse_failures_are_not_repaired():
    g = dict(order_type='Buy', symbol='AAPL', price=123.45, amount=1)
    text = 'place_order(order_type="Buy", symbol="AAPL", price=123.45, amount=1)'
    assert score_fields({'symbol': 'AAPL', 'price': '123.45'}, g, text)['full_call_correct']
    assert not score_fields({'symbol': 'AAPL', 'price': 'bad'}, g, text)['dependent_correct']
    assert not score_fields({'symbol': 'AAPL', 'price': '123.45'}, g, text + '.')['full_call_correct']
    assert not score_fields({'symbol': 'AAPL', 'price': 'True'}, g, text)['dependent_correct']
