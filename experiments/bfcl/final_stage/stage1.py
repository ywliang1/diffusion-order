"""Stage 1: source feasibility and fresh BFCL-state-derived development fixtures.

Run `prepare` / `validate` with the pinned BFCL interpreter. No old outputs/scores
are read. Only development fixtures are generated; no held-out model runs exist.
"""
import argparse
import ast
from collections import Counter
from copy import deepcopy
import hashlib
from importlib import metadata
import json
import math
from pathlib import Path
import random

from experiments.bfcl.inventory import rows

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'results/bfcl_final/stage1'
SEED = 1299011
# BFCL stock symbols with a fixed two-token representation in both local tokenizers.
# TSLA is deliberately excluded: it has three tokens, independently of correctness.
SYMBOLS = ('AAPL', 'GOOG', 'MSFT', 'NVDA', 'ALPH', 'OMEG', 'QUAS', 'NEPT', 'SYNX', 'ZETA')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'))


def data_path():
    return Path(metadata.distribution('bfcl-eval').locate_file('bfcl_eval/data'))


def schemas(data):
    return {r['name']: r for r in rows(data / 'multi_turn_func_doc/trading_bot.json')}


def defaults_from_source(path):
    """Read the public simulator constant without executing arbitrary source."""
    for node in ast.parse(path.read_text()).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'DEFAULT_STATE' for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError('missing TradingBot DEFAULT_STATE')


def audit(data):
    package = data.parent
    sim = package / 'eval_checker/multi_turn_eval/func_source_code/trading_bot.py'
    default = defaults_from_source(sim)
    source = rows(data / 'BFCL_v4_multi_turn_base.json')
    answers = {r['id']: r['ground_truth'] for r in rows(data / 'possible_answer/BFCL_v4_multi_turn_base.json')}
    counts = Counter()
    all_calls = Counter()
    answers_set, resolved_states, relevant_states = set(), set(), set()
    for case in source:
        state = case['initial_config'].get('TradingBot')
        if not isinstance(state, dict):
            continue
        counts['trading_cases'] += 1
        orders = state.get('orders', default['orders'])
        stocks = state.get('stocks', default['stocks'])
        counts['cases_using_default_orders'] += 'orders' not in state
        counts['cases_with_non_record_order_entries'] += any(not isinstance(v, dict) for v in orders.values())
        valid = []
        for oid, record in orders.items():
            if not isinstance(record, dict):
                continue
            symbol = record.get('symbol')
            quote = stocks.get(symbol, {})
            price = quote.get('price') if isinstance(quote, dict) else None
            if not isinstance(price, (int, float)) or isinstance(price, bool) or not math.isfinite(price) or price <= 0:
                continue
            # A historical price equal to the target would permit a direct shortcut.
            if record.get('price') == price:
                counts['order_records_rejected_historical_price_leak'] += 1
                continue
            valid.append((str(oid), symbol, price))
            answers_set.add((symbol, price))
        if valid:
            counts['state_eligible_cases'] += 1
            counts['state_eligible_order_records'] += len(valid)
            resolved_states.add(canonical({'orders': orders, 'stocks': stocks}))
            relevant_states.add(canonical(sorted(valid)))
        for turn in answers[case['id']]:
            names = []
            for call in turn:
                try:
                    parsed = ast.parse(call, mode='eval').body
                    name = parsed.func.id if isinstance(parsed.func, ast.Name) else parsed.func.attr
                except (SyntaxError, AttributeError):
                    counts['unparsed_reference_calls'] += 1
                    continue
                names.append(name)
                all_calls[name] += 1
            counts['native_same_turn_name_quote_place'] += all(n in names for n in ('get_symbol_by_name', 'get_stock_info', 'place_order'))
            counts['native_same_turn_order_quote_place'] += all(n in names for n in ('get_order_details', 'get_stock_info', 'place_order'))
    docs = schemas(data)
    assert docs['get_order_details']['parameters']['required'] == ['order_id']
    assert docs['get_stock_info']['parameters']['required'] == ['symbol']
    assert docs['place_order']['parameters']['properties']['symbol']['type'] == 'string'
    assert docs['place_order']['parameters']['properties']['price']['type'] == 'float'
    return dict(snapshot_version=metadata.version('bfcl-eval'), cases_audited=len(source),
                counts=dict(counts), reference_function_counts=dict(all_calls),
                unique_eligible_resolved_states=len(resolved_states),
                unique_eligible_relevant_states=len(relevant_states),
                unique_symbol_price_answers=len(answers_set),
                interpretation='These are structural counts, not model results. Shared answers/states are not independent examples.',
                source_hashes={str(p.relative_to(package)): sha(p) for p in
                               (sim, data / 'BFCL_v4_multi_turn_base.json',
                                data / 'possible_answer/BFCL_v4_multi_turn_base.json',
                                data / 'multi_turn_func_doc/trading_bot.json')})


def make_source(size, source_id):
    rng = random.Random(f'bfcl-stage1-dev-{SEED}-{size}-{source_id}')
    symbols = rng.sample(SYMBOLS, size)
    # Three digits + two decimal digits, with no omitted trailing zero. The value
    # format fixes the six numeric token slots before a target value is sampled.
    cents = rng.sample([v for v in range(10001, 100000) if v % 10], 3 * size)
    ids = rng.sample(range(10000, 100000), size)
    orders, stocks = {}, {}
    for i, symbol in enumerate(symbols):
        price, historical, volume = (cents[k * size + i] / 100 for k in range(3))
        orders[str(ids[i])] = dict(id=ids[i], order_type='Buy', symbol=symbol,
                                  price=historical, amount=1, status='Completed')
        stocks[symbol] = dict(price=price, volume=volume, percent_change=0., **{'MA(5)': price, 'MA(20)': price})
    target = str(rng.choice(ids))
    anchor_order = list(orders)
    quote_order = list(stocks)
    rng.shuffle(anchor_order)
    rng.shuffle(quote_order)
    return dict(source_id=f'dev-n{size}-s{source_id}', split='dev', seed=SEED,
                table_size=size, target_order_id=int(target),
                anchor_order=anchor_order, quote_order=quote_order,
                state=dict(orders=orders, stocks=stocks, authenticated=True,
                           account_info=dict(account_id=1, balance=1000000., binding_card=1),
                           order_counter=max(ids) + 1, market_status='Open', random_seed=SEED + source_id))


def gold(source):
    order = source['state']['orders'][str(source['target_order_id'])]
    return dict(order_type='Buy', symbol=order['symbol'], price=source['state']['stocks'][order['symbol']]['price'], amount=1)


def item(source, hop, output_layout, input_layout):
    state = source['state']
    anchors = []
    for oid in source['anchor_order']:
        r = state['orders'][oid]
        field = {'historical_price': r['price']} if hop == 2 else {'current_price': state['stocks'][r['symbol']]['price']}
        anchors.append(dict(order_id=int(oid), symbol=r['symbol'], **field))
    quote_field = 'price' if hop == 2 else 'volume'
    quotes = [dict(symbol=s, **{quote_field: state['stocks'][s][quote_field]}) for s in source['quote_order']]
    blocks = [('Historical order records' if hop == 2 else 'Joined order/current-quote records', anchors),
              ('Current stock-price records' if hop == 2 else 'Stock-volume records (not prices)', quotes)]
    if input_layout == 'quotes_first':
        blocks.reverse()
    prompt = (
        'Complete the provided place_order call. Buy 1 share of the SAME stock as historical order '
        f'{source["target_order_id"]}, at its CURRENT quoted price. Use only the snapshots below. '
        'Historical order prices and stock volumes are not current prices. '
        'A joined record, when present, already contains the current price. No explanation.\n'
        'Signature: place_order(order_type: str, symbol: str, price: float, amount: int).\n'
        + '\n'.join(title + ':\n' + '\n'.join(json.dumps(r, separators=(',', ':')) for r in records)
                    for title, records in blocks))
    g = gold(source)
    assert prompt.count(str(g['price'])) == 1, 'dependent answer must occur exactly once in either condition'
    return dict(item_id=f'{source["source_id"]}-h{hop}-{output_layout}-{input_layout}',
                source_id=source['source_id'], split='dev', table_size=source['table_size'], hop=hop,
                output_layout=output_layout, input_layout=input_layout, prompt=prompt, gold=g,
                roles=dict(symbol='prerequisite', price='dependent'),
                known_field_tokens=dict(symbol=2, price=6),
                adaptation='New seeded BFCL-schema/simulator-state-derived task; not a native BFCL question or official leaderboard item.')


def parts(layout):
    from dlm.canvas import Field
    symbol = Field('symbol', 2, role='prerequisite')
    price = Field('price', 6, role='dependent')
    fields = ['symbol="', symbol, '", price=', price] if layout == 'symbol_first' else ['price=', price, ', symbol="', symbol, '"']
    return ['place_order(order_type="Buy", '] + fields + [', amount=1)']


def prepare():
    data = data_path()
    OUT.mkdir(parents=True, exist_ok=True)
    report = audit(data)
    (OUT / 'native_feasibility.json').write_text(json.dumps(report, indent=2) + '\n')
    sources = [make_source(n, sid) for n in (4, 8) for sid in range(4)]
    items = [item(s, hop, out, inp) for s in sources for hop in (2, 1)
             for out in ('symbol_first', 'price_first') for inp in ('orders_first', 'quotes_first')]
    assert len({canonical(gold(s)) for s in sources}) == len(sources)
    for name, records in [('sources.jsonl', sources), ('items.jsonl', items)]:
        path = OUT / name
        text = ''.join(json.dumps(r) + '\n' for r in records)
        if path.exists() and path.read_text() != text:
            raise RuntimeError(f'refusing to replace changed development fixtures: {path}')
        path.write_text(text)
    (OUT / 'schemas.json').write_text(json.dumps({k: schemas(data)[k] for k in
                                                ('get_order_details', 'get_stock_info', 'place_order')}, indent=2) + '\n')
    manifest = dict(stage='stage1-development-only', split='dev', seed=SEED, source_count=len(sources),
                    item_count=len(items), orders=['PF', 'DF', 'CF'], models=['llada', 'dream'],
                    expected_decodes_per_model=3 * len(items),
                    no_heldout_generation=True, no_historical_outputs_or_scores=True,
                    data_sha256={p.name: sha(p) for p in [OUT / 'sources.jsonl', OUT / 'items.jsonl', OUT / 'schemas.json']},
                    code_sha256={str(p.relative_to(ROOT)): sha(p) for p in sorted(Path(__file__).parent.glob('*.py'))})
    (OUT / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps(report, indent=2))
    print('Development source/items:', len(sources), len(items), '; full pilot:', 3 * len(items), 'decodes/model')


def validate():
    from bfcl_eval.eval_checker.multi_turn_eval.func_source_code.trading_bot import TradingBot
    from bfcl_eval.eval_checker.ast_eval.ast_checker import ast_checker
    from bfcl_eval.constants.enums import Language, ReturnFormat
    from bfcl_eval.model_handler.utils import default_decode_ast_prompting
    docs = json.loads((OUT / 'schemas.json').read_text())
    sources = rows(OUT / 'sources.jsonl')
    checks = []
    for s in sources:
        sim = TradingBot()
        sim._load_scenario(deepcopy(s['state']))
        record = sim.get_order_details(s['target_order_id'])
        quote = sim.get_stock_info(record['symbol'])
        g = gold(s)
        assert record['symbol'] == g['symbol'] and quote['price'] == g['price']
        execution = sim.place_order(**g)
        assert 'error' not in execution and execution['price'] == g['price']
        call = f'[place_order(order_type="Buy", symbol="{g["symbol"]}", price={g["price"]}, amount=1)]'
        decoded = default_decode_ast_prompting(call, ReturnFormat.PYTHON)
        target = [{'place_order': {k: [v] for k, v in g.items()}}]
        res = ast_checker([docs['place_order']], decoded, target, Language.PYTHON, 'simple_python', 'qwen3-8b')
        assert res['valid'], res
        wrong = dict(g, price=g['price'] + 1)
        bad = default_decode_ast_prompting(call.replace(f'price={g["price"]}', f'price={wrong["price"]}'), ReturnFormat.PYTHON)
        assert not ast_checker([docs['place_order']], bad, target, Language.PYTHON, 'simple_python', 'qwen3-8b')['valid']
        checks.append(dict(source_id=s['source_id'], simulator_chain=True, simulator_order=True,
                           official_checker_gold=True, official_checker_wrong_price_rejected=True))
    (OUT / 'simulator_validation.json').write_text(json.dumps(dict(checks=checks, all_passed=True), indent=2) + '\n')
    print('Simulator chain, execution, and official AST positives/negatives passed:', len(checks))


def token_audit():
    from dlm.canvas import align, build
    from dlm.models import load_tokenizer, mask_id_of, snapshot_revision, REVISIONS
    items = rows(OUT / 'items.jsonl')
    result = {}
    for name in ('llada', 'dream'):
        assert snapshot_revision(name) == REVISIONS[name]['revision']
        tok, mask = load_tokenizer(name), mask_id_of(name)
        checks = []
        for r in items:
            ps = parts(r['output_layout'])
            canvas = build(tok, mask, r['prompt'], ps)
            found = align(tok, mask, r['prompt'], ps,
                          {k: str(r['gold'][k]) for k in ('symbol', 'price')}, canvas=canvas)
            assert found is not None, (name, r['item_id'])
            assert len(canvas.ids) < 4096, 'context too long for the common pilot limit'
            checks.append(dict(item_id=r['item_id'], tokens=len(canvas.ids), aligned=True,
                               field_tokens={k: len(v) for k, v in found.items()}))
        result[name] = dict(revision=REVISIONS[name]['revision'], checks=checks,
                            min_context=min(r['tokens'] for r in checks), max_context=max(r['tokens'] for r in checks))
    (OUT / 'token_audit.json').write_text(json.dumps(result, indent=2) + '\n')
    print({m: (len(r['checks']), r['min_context'], r['max_context']) for m, r in result.items()})


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('mode', choices=['prepare', 'validate', 'tokens'])
    a = ap.parse_args()
    {'prepare': prepare, 'validate': validate, 'tokens': token_audit}[a.mode]()


if __name__ == '__main__':
    main()
