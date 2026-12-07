"""Prepare and validate new held-out states; never generate model predictions."""
import argparse
from copy import deepcopy
from importlib import metadata
import json
from pathlib import Path
import random

from experiments.bfcl.final_stage.stage1 import ROOT, canonical, data_path, gold, item, parts, rows, schemas, sha

CONFIG_PATH = Path(__file__).with_name('config.json')
CONFIG = json.loads(CONFIG_PATH.read_text())
OUT = ROOT / 'results/bfcl_final/main_v1'
CAL = ROOT / 'results/bfcl_final/calibration_v1'
SEED = CONFIG['data_seed']
SOURCE_COUNT = CONFIG['source_count']
TABLE_SIZE = CONFIG['table_size']
EXPECTED_ITEMS = SOURCE_COUNT * 8
EXPECTED_DECODES = EXPECTED_ITEMS * 3


def save(name, value, jsonl=False):
    OUT.mkdir(parents=True, exist_ok=True)
    text = ''.join(json.dumps(r) + '\n' for r in value) if jsonl else json.dumps(value, indent=2) + '\n'
    path = OUT / name
    if path.exists() and path.read_text() != text:
        raise RuntimeError(f'Refusing to overwrite changed main-study artifact: {path}')
    path.write_text(text)


def make_source(sid, symbols):
    size = TABLE_SIZE
    rng = random.Random(f'bfcl-main-v1-test-{SEED}-{size}-{sid}')
    chosen = rng.sample(symbols, size)
    cents = rng.sample([v for v in range(10001, 100000) if v % 10], 3 * size)
    ids = rng.sample(range(10000, 100000), size)
    orders, stocks = {}, {}
    for i, symbol in enumerate(chosen):
        price, historical, volume = (cents[k * size + i] / 100 for k in range(3))
        orders[str(ids[i])] = dict(id=ids[i], order_type='Buy', symbol=symbol,
                                  price=historical, amount=1, status='Completed')
        stocks[symbol] = dict(price=price, volume=volume, percent_change=0., **{'MA(5)': price, 'MA(20)': price})
    target = str(rng.choice(ids))
    target_symbol = orders[target]['symbol']
    anchor_order, quote_order = list(orders), list(stocks)
    rng.shuffle(anchor_order)
    rng.shuffle(quote_order)
    k = CONFIG['position_strata']
    positions = [round(i * (size - 1) / (k - 1)) for i in range(k)]
    quote_positions = positions.copy()
    random.Random(f'main-quote-position-{SEED}-{sid // k}').shuffle(quote_positions)
    anchor_index, quote_index = positions[sid % k], quote_positions[sid % k]
    anchor_order.remove(target)
    anchor_order.insert(anchor_index, target)
    quote_order.remove(target_symbol)
    quote_order.insert(quote_index, target_symbol)
    return dict(source_id=f'main1-test-n{size}-s{sid:04d}', split='test', seed=SEED,
                table_size=size, target_order_id=int(target), anchor_order=anchor_order, quote_order=quote_order,
                position_stratum=sid % k, target_anchor_index=anchor_index, target_quote_index=quote_index,
                state=dict(orders=orders, stocks=stocks, authenticated=True,
                    account_info=dict(account_id=1, balance=1000000., binding_card=1),
                    order_counter=max(ids) + 1, market_status='Open', random_seed=SEED + sid))


def prepare():
    from experiments.bfcl.final_stage.calibration.run import verify as verify_calibration
    verify_calibration()
    decision = json.loads((CAL / 'dev-gpu-summary.json').read_text())
    assert decision['suggested_size'] == TABLE_SIZE, 'must follow the frozen development difficulty rule'
    pool = json.loads((CAL / 'symbol_pool.json').read_text())
    save('symbol_pool.json', pool)
    sources = [make_source(i, pool['symbols']) for i in range(SOURCE_COUNT)]
    old_paths = [ROOT / 'results/bfcl_final/stage1/sources.jsonl', CAL / 'sources.jsonl']
    exposed = [s for path in old_paths for s in rows(path)]
    old_states = {canonical(s['state']) for s in exposed}
    old_answers = {canonical(gold(s)) for s in exposed}
    assert len({canonical(s['state']) for s in sources}) == SOURCE_COUNT
    assert len({canonical(gold(s)) for s in sources}) == SOURCE_COUNT
    assert not any(canonical(s['state']) in old_states or canonical(gold(s)) in old_answers for s in sources)
    items = []
    for s in sources:
        for hop in (2, 1):
            for out in ('symbol_first', 'price_first'):
                for inp in ('orders_first', 'quotes_first'):
                    r = item(s, hop, out, inp)
                    r.update(split='test', position_stratum=s['position_stratum'])
                    items.append(r)
    assert len(items) == EXPECTED_ITEMS
    save('sources.jsonl', sources, True)
    save('items.jsonl', items, True)
    docs = schemas(data_path())
    save('schemas.json', {k: docs[k] for k in ('get_order_details', 'get_stock_info', 'place_order')})
    save('design_decision.json', dict(selected_size=TABLE_SIZE, source_count=SOURCE_COUNT,
         selection='smallest qualifying size under the rule fixed before calibration',
         calibration_summary_sha256=sha(CAL / 'dev-gpu-summary.json'),
         calibration_freeze_sha256=sha(CAL / 'freeze.json'),
         candidate_sizes=decision['candidate_sizes'], excluded_source_count=len(exposed),
         excluded_source_file_sha256={str(p.relative_to(ROOT)): sha(p) for p in old_paths},
         exact_source_and_gold_overlap_with_development=0,
         symbol_vocabulary='same pinned pool as development; unseen states, not unseen symbols'))
    names = ('symbol_pool.json', 'sources.jsonl', 'items.jsonl', 'schemas.json', 'design_decision.json')
    save('manifest.json', dict(study=CONFIG['study'], split='test', config=CONFIG,
         source_count=SOURCE_COUNT, item_count=len(items), expected_decodes_per_model=EXPECTED_DECODES,
         data_sha256={n: sha(OUT / n) for n in names}))
    print(f'Prepared {SOURCE_COUNT} held-out states, {len(items)} conditions; {EXPECTED_DECODES} decodes/model')


def validate():
    from bfcl_eval.eval_checker.multi_turn_eval.func_source_code.trading_bot import TradingBot
    from bfcl_eval.eval_checker.ast_eval.ast_checker import ast_checker
    from bfcl_eval.constants.enums import Language, ReturnFormat
    from bfcl_eval.model_handler.utils import default_decode_ast_prompting
    package = data_path().parent
    save('source_provenance.json', dict(bfcl_version=metadata.version('bfcl-eval'),
        source_sha256={str(p.relative_to(package)): sha(p) for p in (
            package / 'eval_checker/multi_turn_eval/func_source_code/trading_bot.py',
            package / 'eval_checker/ast_eval/ast_checker.py', data_path() / 'multi_turn_func_doc/trading_bot.json')}))
    docs = json.loads((OUT / 'schemas.json').read_text())
    assert docs['place_order'] == schemas(data_path())['place_order']
    checks = []
    for s in rows(OUT / 'sources.jsonl'):
        sim = TradingBot()
        sim._load_scenario(deepcopy(s['state']))
        order = sim.get_order_details(s['target_order_id'])
        quote = sim.get_stock_info(order['symbol'])
        g = gold(s)
        assert order['symbol'] == g['symbol'] and quote['price'] == g['price']
        executed = sim.place_order(**g)
        assert 'error' not in executed and executed['price'] == g['price']
        target = [{'place_order': {k: [v] for k, v in g.items()}}]
        for price, expected in ((g['price'], True), (g['price'] + 1, False)):
            call = f'[place_order(order_type="Buy", symbol="{g["symbol"]}", price={price}, amount=1)]'
            decoded = default_decode_ast_prompting(call, ReturnFormat.PYTHON)
            result = ast_checker([docs['place_order']], decoded, target, Language.PYTHON, 'simple_python', 'qwen3-8b')
            assert result['valid'] == expected, result
        checks.append(dict(source_id=s['source_id'], simulator_chain=True, simulator_order=True,
                           official_gold=True, official_wrong_price_rejected=True))
    save('simulator_validation.json', dict(checks=checks, all_passed=len(checks) == SOURCE_COUNT,
         data_sha256=json.loads((OUT / 'manifest.json').read_text())['data_sha256']))
    print(f'All {len(checks)} simulator executions and official gold/wrong-price checks passed')


def tokens():
    from dlm.canvas import align, build
    from dlm.models import load_tokenizer, mask_id_of, snapshot_revision, REVISIONS
    models = {}
    for m in CONFIG['models']:
        assert snapshot_revision(m) == REVISIONS[m]['revision']
        tok, mask = load_tokenizer(m), mask_id_of(m)
        checks = []
        for r in rows(OUT / 'items.jsonl'):
            canvas = build(tok, mask, r['prompt'], parts(r['output_layout']))
            aligned = align(tok, mask, r['prompt'], parts(r['output_layout']),
                            {k: str(r['gold'][k]) for k in ('symbol', 'price')}, canvas=canvas)
            assert aligned is not None and len(canvas.ids) < CONFIG['context_limit'], (m, r['item_id'])
            checks.append(dict(item_id=r['item_id'], tokens=len(canvas.ids), aligned=True))
        models[m] = dict(revision=REVISIONS[m]['revision'], checks=checks,
                        min_context=min(c['tokens'] for c in checks), max_context=max(c['tokens'] for c in checks))
    save('token_audit.json', dict(models=models, data_sha256=json.loads((OUT / 'manifest.json').read_text())['data_sha256']))
    print({m: (len(v['checks']), v['min_context'], v['max_context']) for m, v in models.items()})


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode', choices=['prepare', 'validate', 'tokens'])
    globals()[p.parse_args().mode]()
