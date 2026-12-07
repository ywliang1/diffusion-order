"""Fresh Stage 1 model pilot. Requires completed preparation, checks, and freeze.

    .venv/bin/python -m experiments.bfcl.final_stage.stage1_run freeze
    .venv/bin/python -m experiments.bfcl.final_stage.stage1_run run --model llada --device cuda:0 --trace dev

For a time-limited CPU plumbing smoke, add --source-limit 1 --size 4
--output-layout symbol_first --input-layout orders_first --dtype float32
--max-seconds 180. This is not the full GPU development pilot.
"""
import argparse
import ast
import json
import math
from pathlib import Path
import signal
import socket
import subprocess
import time

from .stage1 import OUT, ROOT, parts, rows, sha


def code_hashes():
    paths = list(Path(__file__).parent.glob('*.py')) + [Path(__file__).parent / 'STAGE1_PROTOCOL.md']
    paths += [ROOT / 'dlm' / f'{name}.py' for name in ('models', 'decoder', 'canvas', 'schedules')]
    return {str(p.relative_to(ROOT)): sha(p) for p in sorted(paths)}


def freeze():
    assert json.loads((OUT / 'simulator_validation.json').read_text())['all_passed']
    tokens = json.loads((OUT / 'token_audit.json').read_text())
    assert all(len(tokens[m]['checks']) == 64 for m in ('llada', 'dream'))
    value = dict(code_sha256=code_hashes(), data_sha256=json.loads((OUT / 'manifest.json').read_text())['data_sha256'],
                 protocol='STAGE1_PROTOCOL.md', models={m: tokens[m]['revision'] for m in tokens},
                 scope='development only; not a held-out preregistration')
    path = OUT / 'pilot_freeze.json'
    if path.exists() and json.loads(path.read_text()) != value:
        raise RuntimeError('freeze changed: record a new pilot version/amendment, do not overwrite')
    path.write_text(json.dumps(value, indent=2) + '\n')
    print('Pilot frozen:', sha(path))


def score_fields(pred, gold, text):
    symbol = pred['symbol'].strip() == gold['symbol']
    try:
        price = ast.literal_eval(pred['price'].strip())
    except (SyntaxError, ValueError):
        price = None
    price_ok = (isinstance(price, (int, float)) and not isinstance(price, bool)
                and math.isfinite(price) and abs(price - gold['price']) < 1e-8)
    try:
        node = ast.parse(text, mode='eval').body
        assert isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'place_order'
        assert not node.args and len(node.keywords) == 4
        params = {k.arg: ast.literal_eval(k.value) for k in node.keywords}
        assert set(params) == set(gold)
        parse_ok = True
        call_ok = params == gold
    except (SyntaxError, ValueError, AssertionError):
        parse_ok = call_ok = False
    return dict(symbol_correct=symbol, dependent_correct=price_ok,
                both_fields_correct=symbol and price_ok, parse_valid=parse_ok, full_call_correct=call_ok)


def run(a):
    import torch
    from transformers import AutoModel
    from dlm.canvas import build
    from dlm.decoder import Job, decode_one
    from dlm.models import Bundle, END_TOKENS, environment, load, load_tokenizer, REVISIONS, snapshot_revision, weights_path
    from dlm.schedules import make

    frozen = json.loads((OUT / 'pilot_freeze.json').read_text())
    assert frozen['code_sha256'] == code_hashes(), 'source changed after pilot freeze'
    for name, expected in frozen['data_sha256'].items():
        assert sha(OUT / name) == expected, 'data changed after freeze'
    items = rows(OUT / 'items.jsonl')
    if a.size:
        items = [r for r in items if r['table_size'] == a.size]
    if a.output_layout:
        items = [r for r in items if r['output_layout'] == a.output_layout]
    if a.input_layout:
        items = [r for r in items if r['input_layout'] == a.input_layout]
    if a.source_limit:
        keep = sorted({r['source_id'] for r in items})[:a.source_limit]
        items = [r for r in items if r['source_id'] in keep]
    assert items
    settings = {k: v for k, v in vars(a).items() if k != 'mode'}
    contract = dict(settings=settings, freeze_sha256=sha(OUT / 'pilot_freeze.json'), expected_rows=3 * len(items))
    folder = OUT / 'traces'
    folder.mkdir(exist_ok=True)
    path = folder / f'{a.trace}-{a.model}.jsonl'
    state_path = folder / f'{a.trace}-{a.model}.state.json'
    if state_path.exists():
        previous = json.loads(state_path.read_text())
        assert previous['contract'] == contract, 'refusing stale/mismatched resume settings'
    seen = {r['run_id'] for r in rows(path)} if path.exists() and path.stat().st_size else set()
    state_path.write_text(json.dumps(dict(status='loading', contract=contract), indent=2) + '\n')
    torch.set_num_threads(a.threads)
    start = time.monotonic()
    torch.manual_seed(1299011)
    if a.device == 'cpu':
        assert a.dtype == 'float32', 'CPU smoke is explicitly float32'
        assert snapshot_revision(a.model) == REVISIONS[a.model]['revision']
        tok = load_tokenizer(a.model)
        model = AutoModel.from_pretrained(weights_path(a.model), trust_remote_code=True,
                                         torch_dtype=torch.float32, low_cpu_mem_usage=True).eval()
        mask = model.config.mask_token_id
        bundle = Bundle(name=a.model, model=model, tok=tok, mask_id=mask,
                        end_ids=tuple(tok.convert_tokens_to_ids(s) for s in END_TOKENS[a.model]),
                        device='cpu', meta=dict(environment(a.model), dtype='float32', device='cpu'))
    else:
        assert a.device.startswith('cuda:') and a.dtype == 'bfloat16'
        bundle = load(a.model, int(a.device.split(':')[1]))
        if a.expect_gpu:
            assert a.expect_gpu in bundle.meta['gpu_name']
    print('MODEL LOADED', a.model, a.device, 'seconds', round(time.monotonic() - start, 2), flush=True)
    completed, status = len(seen), 'complete'
    def expired(signum, frame):
        raise TimeoutError('CPU smoke time limit reached')
    if a.max_seconds:
        signal.signal(signal.SIGALRM, expired)
        signal.setitimer(signal.ITIMER_REAL, max(1, a.max_seconds - (time.monotonic() - start)))
    try:
        with path.open('a', buffering=1) as stream:
            for r in items:
                canvas = build(bundle.tok, bundle.mask_id, r['prompt'], parts(r['output_layout']))
                for order in ('PF', 'DF', 'CF'):
                    rid = f'{a.model}-{r["item_id"]}-{order}'
                    if rid in seen:
                        continue
                    tick = time.monotonic()
                    sched = make(order, roles=canvas.roles, tie_seed=1299011)
                    result = decode_one(bundle, Job(canvas.ids, canvas.masked_positions(), sched,
                                                     canvas.field_of(), canvas.roles))
                    pred = {k: bundle.tok.decode([result['ids'][p] for p in ps]) for k, ps in canvas.fields.items()}
                    text = bundle.tok.decode(result['ids'][canvas.prompt_len:])
                    record = dict(run_id=rid, item_id=r['item_id'], source_id=r['source_id'], hop=r['hop'],
                                  output_layout=r['output_layout'], input_layout=r['input_layout'], order=order,
                                  table_size=r['table_size'], gold=r['gold'], predicted=pred, text=text,
                                  **score_fields(pred, r['gold'], text), steps=result['steps'],
                                  seconds=time.monotonic() - tick, forward_passes=len(result['steps']),
                                  prompt_tokens=canvas.prompt_len,
                                  meta=dict(bundle.meta, freeze_sha256=contract['freeze_sha256'], host=socket.getfqdn(),
                                            settings=settings, fixture_sha256=frozen['data_sha256']['items.jsonl']))
                    stream.write(json.dumps(record) + '\n')
                    completed += 1
                    seen.add(rid)
                    print('PROGRESS', completed, '/', contract['expected_rows'], rid,
                          'correct', record['both_fields_correct'], 'seconds', round(record['seconds'], 2), flush=True)
    except TimeoutError as exc:
        status = 'time_limited_partial'
        print(str(exc), flush=True)
    finally:
        if a.max_seconds:
            signal.setitimer(signal.ITIMER_REAL, 0)
        state_path.write_text(json.dumps(dict(status=status, completed_rows=completed,
                                              total_seconds=time.monotonic() - start, contract=contract), indent=2) + '\n')
    print('FINISHED', status, completed, '/', contract['expected_rows'], flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest='mode', required=True)
    sub.add_parser('freeze')
    p = sub.add_parser('run')
    p.add_argument('--model', choices=['llada', 'dream'], required=True)
    p.add_argument('--device', default='cuda:0')
    p.add_argument('--dtype', choices=['float32', 'bfloat16'], default='bfloat16')
    p.add_argument('--trace', required=True)
    p.add_argument('--threads', type=int, default=8)
    p.add_argument('--source-limit', type=int, default=0)
    p.add_argument('--size', type=int, choices=[4, 8])
    p.add_argument('--output-layout', choices=['symbol_first', 'price_first'])
    p.add_argument('--input-layout', choices=['orders_first', 'quotes_first'])
    p.add_argument('--expect-gpu')
    p.add_argument('--max-seconds', type=int, default=0)
    a = ap.parse_args()
    freeze() if a.mode == 'freeze' else run(a)


if __name__ == '__main__':
    main()
