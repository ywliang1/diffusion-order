"""Development calibration v1, separate from the completed Stage 1 pilot."""
import argparse
from copy import deepcopy
import json
from importlib import metadata
from pathlib import Path
import random
import string

from experiments.bfcl.final_stage.stage1 import ROOT, canonical, data_path, gold, item, parts, rows, schemas, sha

OUT = ROOT / 'results/bfcl_final/calibration_v1'
SEED = 1299029
SIZES = (16, 32, 64)
SOURCES_PER_SIZE = 8


def save(name, value, jsonl=False):
    OUT.mkdir(parents=True, exist_ok=True)
    text = (''.join(json.dumps(r) + '\n' for r in value) if jsonl
            else json.dumps(value, indent=2) + '\n')
    p = OUT / name
    if p.exists() and p.read_text() != text:
        raise RuntimeError(f'Refusing to overwrite changed calibration artifact: {p}')
    p.write_text(text)


def pool():
    from dlm.models import load_tokenizer, REVISIONS
    rng = random.Random(SEED)
    candidates, seen = [], set()
    while len(candidates) < 8192:
        symbol = ''.join(rng.choices(string.ascii_uppercase, k=4))
        if symbol not in seen:
            seen.add(symbol)
            candidates.append(symbol)
    tokenizers = {m: load_tokenizer(m) for m in ('llada', 'dream')}
    enc = {m: t(candidates, add_special_tokens=False)['input_ids'] for m, t in tokenizers.items()}
    accepted = [s for i, s in enumerate(candidates) if all(
        len(enc[m][i]) == 2 and t.decode(enc[m][i]) == s for m, t in tokenizers.items())][:256]
    assert len(accepted) == 256, 'insufficient common two-token symbols'
    save('symbol_pool.json', dict(seed=SEED, symbols=accepted, models=REVISIONS,
         description='Invented four-letter simulator symbols; schema-valid strings, not native BFCL ticker vocabulary.'))
    print('Common two-token symbol pool:', len(accepted))


def make_source(size, sid, symbols):
    rng = random.Random(f'bfcl-calibration-v1-{SEED}-{size}-{sid}')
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
    # Cover the entire table, including both endpoints, without consulting outputs.
    positions = [round(i * (size - 1) / (SOURCES_PER_SIZE - 1)) for i in range(SOURCES_PER_SIZE)]
    quote_positions = positions.copy()
    random.Random(f'quote-position-{SEED}-{size}').shuffle(quote_positions)
    anchor_order.remove(target)
    anchor_order.insert(positions[sid], target)
    quote_order.remove(target_symbol)
    quote_order.insert(quote_positions[sid], target_symbol)
    return dict(source_id=f'cal1-dev-n{size}-s{sid}', split='dev', seed=SEED,
                table_size=size, target_order_id=int(target), anchor_order=anchor_order,
                quote_order=quote_order, target_anchor_index=positions[sid],
                target_quote_index=quote_positions[sid],
                state=dict(orders=orders, stocks=stocks, authenticated=True,
                           account_info=dict(account_id=1, balance=1000000., binding_card=1),
                           order_counter=max(ids) + 1, market_status='Open', random_seed=SEED + sid))


def prepare():
    symbols = json.loads((OUT / 'symbol_pool.json').read_text())['symbols']
    sources = [make_source(n, sid, symbols) for n in SIZES for sid in range(SOURCES_PER_SIZE)]
    items = [item(s, hop, out, inp) for s in sources for hop in (2, 1)
             for out in ('symbol_first', 'price_first') for inp in ('orders_first', 'quotes_first')]
    assert len({canonical(gold(s)) for s in sources}) == len(sources)
    assert len(items) == 192
    save('sources.jsonl', sources, True)
    save('items.jsonl', items, True)
    docs = schemas(data_path())
    save('schemas.json', {k: docs[k] for k in ('get_order_details', 'get_stock_info', 'place_order')})
    save('manifest.json', dict(stage='calibration-v1-development-only', seed=SEED,
         sizes=list(SIZES), sources_per_size=SOURCES_PER_SIZE, source_count=len(sources),
         item_count=len(items), expected_decodes_per_model=3 * len(items),
         models=['llada', 'dream'], orders=['PF', 'DF', 'CF'],
         no_heldout_generation=True, no_historical_outputs_or_scores=True,
         data_sha256={n: sha(OUT / n) for n in ('symbol_pool.json', 'sources.jsonl', 'items.jsonl', 'schemas.json')}))
    print('Prepared:', len(sources), 'sources,', len(items), 'conditions,', len(items) * 3, 'decodes/model')


def validate():
    from bfcl_eval.eval_checker.multi_turn_eval.func_source_code.trading_bot import TradingBot
    from bfcl_eval.eval_checker.ast_eval.ast_checker import ast_checker
    from bfcl_eval.constants.enums import Language, ReturnFormat
    from bfcl_eval.model_handler.utils import default_decode_ast_prompting
    package = data_path().parent
    save('source_provenance.json', dict(bfcl_version=metadata.version('bfcl-eval'),
         source_sha256={str(p.relative_to(package)): sha(p) for p in (
             package / 'eval_checker/multi_turn_eval/func_source_code/trading_bot.py',
             package / 'eval_checker/ast_eval/ast_checker.py',
             data_path() / 'multi_turn_func_doc/trading_bot.json')}))
    docs = json.loads((OUT / 'schemas.json').read_text())
    checks = []
    for s in rows(OUT / 'sources.jsonl'):
        sim = TradingBot()
        sim._load_scenario(deepcopy(s['state']))
        record = sim.get_order_details(s['target_order_id'])
        quote = sim.get_stock_info(record['symbol'])
        g = gold(s)
        assert record['symbol'] == g['symbol'] and quote['price'] == g['price']
        execution = sim.place_order(**g)
        assert 'error' not in execution and execution['price'] == g['price']
        target = [{'place_order': {k: [v] for k, v in g.items()}}]
        for price, expected in ((g['price'], True), (g['price'] + 1, False)):
            text = f'[place_order(order_type="Buy", symbol="{g["symbol"]}", price={price}, amount=1)]'
            decoded = default_decode_ast_prompting(text, ReturnFormat.PYTHON)
            checked = ast_checker([docs['place_order']], decoded, target, Language.PYTHON, 'simple_python', 'qwen3-8b')
            assert checked['valid'] == expected, checked
        checks.append(dict(source_id=s['source_id'], simulator_chain=True, simulator_order=True,
                           official_gold=True, official_wrong_price_rejected=True))
    save('simulator_validation.json', dict(checks=checks, all_passed=len(checks) == 24,
         data_sha256=json.loads((OUT / 'manifest.json').read_text())['data_sha256']))
    print('Simulator and official AST positive/negative checks:', len(checks), 'passed')


def tokens():
    from dlm.canvas import align, build
    from dlm.models import load_tokenizer, mask_id_of, snapshot_revision, REVISIONS
    result = {}
    for m in ('llada', 'dream'):
        assert snapshot_revision(m) == REVISIONS[m]['revision']
        tok, mask = load_tokenizer(m), mask_id_of(m)
        checks = []
        for r in rows(OUT / 'items.jsonl'):
            canvas = build(tok, mask, r['prompt'], parts(r['output_layout']))
            aligned = align(tok, mask, r['prompt'], parts(r['output_layout']),
                            {k: str(r['gold'][k]) for k in ('symbol', 'price')}, canvas=canvas)
            assert aligned is not None, (m, r['item_id'])
            assert len(canvas.ids) < 4096, (m, r['item_id'], len(canvas.ids))
            checks.append(dict(item_id=r['item_id'], table_size=r['table_size'], hop=r['hop'],
                               tokens=len(canvas.ids), aligned=True))
        result[m] = dict(revision=REVISIONS[m]['revision'], checks=checks,
                         min_context=min(r['tokens'] for r in checks), max_context=max(r['tokens'] for r in checks))
    save('token_audit.json', dict(models=result, data_sha256=json.loads((OUT / 'manifest.json').read_text())['data_sha256']))
    print({m: (len(v['checks']), v['min_context'], v['max_context']) for m, v in result.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['pool', 'prepare', 'validate', 'tokens'])
    a = parser.parse_args()
    globals()[a.mode]()


if __name__ == '__main__':
    main()
