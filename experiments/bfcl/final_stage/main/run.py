"""Frozen held-out main runner; calibrated design and all development files stay unchanged."""
import argparse
from datetime import datetime, timezone
import fcntl
import json
from pathlib import Path
import re
import socket
import subprocess
import time

from .prepare import OUT, ROOT, CAL, CONFIG, EXPECTED_ITEMS, EXPECTED_DECODES, SOURCE_COUNT, parts, rows, save, sha
from experiments.bfcl.final_stage.stage1_run import score_fields

SHARDS_PER_MODEL = 4


def source_shard(source):
    index = int(source['source_id'].rsplit('-s', 1)[1])
    return (index // CONFIG['position_strata'] + source['position_stratum']) % SHARDS_PER_MODEL


def trace_stem(model, trace, shard):
    return f'{trace}-{model}-shard{shard:02d}of{SHARDS_PER_MODEL:02d}'


def code_hashes():
    folder = Path(__file__).parent
    files = list(folder.glob('*.py')) + [folder / 'PREREG.md', folder / 'run_gpu.sh', folder / 'config.json']
    calibration = folder.parent / 'calibration'
    files += list(calibration.glob('*.py')) + [calibration / 'PROTOCOL.md', calibration / 'run_gpu.sh']
    files += [folder.parent / n for n in ('stage1.py', 'stage1_run.py')]
    files += [ROOT / 'dlm' / f'{n}.py' for n in ('models', 'decoder', 'canvas', 'schedules')]
    files += [ROOT / 'experiments/bfcl/inventory.py']
    return {str(p.relative_to(ROOT)): sha(p) for p in sorted(files)}


def freeze():
    from experiments.bfcl.final_stage.calibration.run import verify as verify_calibration
    verify_calibration()
    if (OUT / 'freeze.json').exists():
        verify()
        print('Existing main-study freeze verified:', sha(OUT / 'freeze.json'))
        return
    if list((OUT / 'traces').glob('*.jsonl')) and not (OUT / 'freeze.json').exists():
        raise RuntimeError('Cannot create the main freeze after model outputs exist')
    manifest = json.loads((OUT / 'manifest.json').read_text())
    assert manifest['config'] == CONFIG and manifest['split'] == 'test'
    assert manifest['item_count'] == EXPECTED_ITEMS and manifest['source_count'] == SOURCE_COUNT
    data = manifest['data_sha256']
    for name, expected in data.items(): assert sha(OUT / name) == expected
    sim = json.loads((OUT / 'simulator_validation.json').read_text())
    assert sim['all_passed'] and len(sim['checks']) == SOURCE_COUNT and sim['data_sha256'] == data
    audit = json.loads((OUT / 'token_audit.json').read_text())
    assert audit['data_sha256'] == data and set(audit['models']) == set(CONFIG['models'])
    expected_ids = {r['item_id'] for r in rows(OUT / 'items.jsonl')}
    for model, r in audit['models'].items():
        assert len(r['checks']) == EXPECTED_ITEMS and {c['item_id'] for c in r['checks']} == expected_ids
        assert all(c['aligned'] and c['tokens'] < CONFIG['context_limit'] for c in r['checks'])
    hashes = dict(data)
    hashes.update({n: sha(OUT / n) for n in ('manifest.json', 'simulator_validation.json', 'token_audit.json',
                                          'source_provenance.json')})
    save('freeze.json', dict(scope='bfcl-derived-main-v1 held-out test', config=CONFIG,
         frozen_at_utc=datetime.now(timezone.utc).isoformat(),
         git_commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
         git_dirty=bool(subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=ROOT, text=True).strip()),
         code_sha256=code_hashes(), data_sha256=hashes,
         models={m: r['revision'] for m, r in audit['models'].items()},
         parent_calibration_freeze_sha256=sha(CAL / 'freeze.json')))
    print('Main-study freeze:', sha(OUT / 'freeze.json'))


def verify():
    f = json.loads((OUT / 'freeze.json').read_text())
    if f['code_sha256'] != code_hashes():
        raise RuntimeError('Main-study source changed after freeze; stop and record a new protocol/version.')
    for name, expected in f['data_sha256'].items():
        if sha(OUT / name) != expected:
            raise RuntimeError(f'Frozen main-study artifact changed: {name}')
    return f


def records(model, trace, shard_index=None):
    """Read and validate partial or complete traces before resume/analysis."""
    frozen = verify()
    items = [r for r in rows(OUT / 'items.jsonl') if shard_index is None or source_shard(r) == shard_index]
    expected = {f'{model}-{r["item_id"]}-{o}': (r, o) for r in items for o in ('PF', 'DF', 'CF')}
    found = []
    shards = range(SHARDS_PER_MODEL) if shard_index is None else (shard_index,)
    for shard in shards:
        path = OUT / 'traces' / f'{trace_stem(model, trace, shard)}.jsonl'
        subset = rows(path) if path.exists() and path.stat().st_size else []
        assert all(source_shard(r) == shard and r['meta']['settings']['shard_index'] == shard for r in subset)
        found.extend(subset)
    seen = set()
    for r in found:
        rid = r['run_id']
        if rid in seen or rid not in expected: raise RuntimeError(f'Duplicate or unknown run ID: {rid}')
        seen.add(rid)
        source, order = expected[rid]
        assert r['item_id'] == source['item_id'] and r['order'] == order
        for key in ('source_id', 'hop', 'table_size', 'output_layout', 'input_layout', 'gold', 'split', 'position_stratum'):
            assert r[key] == source[key], (rid, key)
        assert r['meta']['freeze_sha256'] == sha(OUT / 'freeze.json')
        assert r['meta']['fixture_sha256'] == frozen['data_sha256']['items.jsonl']
        assert r['meta']['model_revision'] == frozen['models'][model]
        assert r['meta']['dtype'] == 'bfloat16'
        assert r['meta']['device'].startswith('cuda:') and r['split'] == 'test'
        assert r['forward_passes'] == len(r['steps']) == 8
        assert len({s['pos'] for s in r['steps']}) == 8
        roles = [s['role'] for s in r['steps']]
        assert roles.count('prerequisite') == 2 and roles.count('dependent') == 6
        if order == 'PF': assert roles[:2] == ['prerequisite'] * 2
        if order == 'DF': assert roles[:6] == ['dependent'] * 6
        assert all(r[k] == v for k, v in score_fields(r['predicted'], source['gold'], r['text']).items())
    return found, expected


def preflight(a):
    import torch
    from dlm.models import REVISIONS, snapshot_revision
    f = verify()
    if snapshot_revision(a.model) != REVISIONS[a.model]['revision'] or f['models'][a.model] != REVISIONS[a.model]['revision']:
        raise RuntimeError(f'Missing or changed pinned {a.model} snapshot')
    if not torch.cuda.is_available() or a.gpu >= torch.cuda.device_count():
        raise RuntimeError(f'CUDA device {a.gpu} unavailable; run on a GPU host')
    torch.cuda.set_device(a.gpu)
    name = torch.cuda.get_device_name(a.gpu)
    if a.expect_gpu and a.expect_gpu not in name: raise RuntimeError(f'Unexpected GPU: {name}')
    if not torch.cuda.is_bf16_supported(including_emulation=False): raise RuntimeError('Native bf16 required')
    if not 0 <= a.shard_index < SHARDS_PER_MODEL: raise RuntimeError('Invalid shard index')
    print(f'Preflight passed: {a.model}, shard {a.shard_index}/{SHARDS_PER_MODEL}, {name}, cuda:{a.gpu}, bf16', flush=True)


def write_state(path, value):
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, indent=2) + '\n')
    temporary.replace(path)


def run(a):
    if a.check:
        return _run(a)
    folder = OUT / 'traces'
    folder.mkdir(exist_ok=True)
    with (folder / f'{trace_stem(a.model, a.trace, a.shard_index)}.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError('Another process is writing this trace/model; use only one writer') from exc
        return _run(a)


def _run(a):
    import torch
    from dlm.canvas import build
    from dlm.decoder import Job, decode_one
    from dlm.models import load
    from dlm.schedules import make
    preflight(a)
    if a.check: return
    found, expected = records(a.model, a.trace, a.shard_index)
    settings = {k: v for k, v in vars(a).items() if k not in ('mode', 'check')}
    contract = dict(settings=settings, freeze_sha256=sha(OUT / 'freeze.json'), expected_rows=len(expected))
    folder = OUT / 'traces'
    folder.mkdir(exist_ok=True)
    stem = trace_stem(a.model, a.trace, a.shard_index)
    state_path = folder / f'{stem}.state.json'
    previous_seconds = 0
    if state_path.exists():
        previous = json.loads(state_path.read_text())
        if previous['contract'] != contract: raise RuntimeError('Resume settings differ; use the identical command')
        previous_seconds = previous.get('total_seconds', 0)
    elif found:
        raise RuntimeError('Trace exists without its resume contract')
    if len(found) == len(expected):
        write_state(state_path, dict(status='complete', completed_rows=len(found),
            total_seconds=previous_seconds, contract=contract))
        print(f'Already complete: {len(found)}/{len(expected)}; no model load needed', flush=True)
        return
    start = time.monotonic()
    seen = {r['run_id'] for r in found}
    status = 'loading'
    def state():
        write_state(state_path, dict(status=status, completed_rows=len(seen),
            total_seconds=previous_seconds + time.monotonic() - start, contract=contract))
    state()
    try:
        torch.set_num_threads(8)
        torch.manual_seed(CONFIG['decode_seed'])
        bundle = load(a.model, a.gpu)
        status = 'running'
        state()
        with (folder / f'{stem}.jsonl').open('a', buffering=1) as stream:
            for r in rows(OUT / 'items.jsonl'):
                if source_shard(r) != a.shard_index: continue
                canvas = build(bundle.tok, bundle.mask_id, r['prompt'], parts(r['output_layout']))
                for order in ('PF', 'DF', 'CF'):
                    rid = f'{a.model}-{r["item_id"]}-{order}'
                    if rid in seen: continue
                    tick = time.monotonic()
                    sched = make(order, roles=canvas.roles, tie_seed=CONFIG['decode_seed'])
                    result = decode_one(bundle, Job(canvas.ids, canvas.masked_positions(), sched,
                                                     canvas.field_of(), canvas.roles))
                    pred = {k: bundle.tok.decode([result['ids'][p] for p in ps]) for k, ps in canvas.fields.items()}
                    text = bundle.tok.decode(result['ids'][canvas.prompt_len:])
                    record = dict(run_id=rid, **{k: r[k] for k in ('item_id', 'source_id', 'hop',
                        'table_size', 'output_layout', 'input_layout', 'gold', 'split', 'position_stratum')}, order=order,
                        predicted=pred, text=text, **score_fields(pred, r['gold'], text),
                        steps=result['steps'], seconds=time.monotonic() - tick,
                        forward_passes=len(result['steps']), prompt_tokens=canvas.prompt_len,
                        meta=dict(bundle.meta, dtype='bfloat16', device=f'cuda:{a.gpu}', settings=settings,
                            host=socket.getfqdn(), freeze_sha256=contract['freeze_sha256'],
                            fixture_sha256=json.loads((OUT / 'freeze.json').read_text())['data_sha256']['items.jsonl']))
                    stream.write(json.dumps(record) + '\n')
                    seen.add(rid)
                    state()
                    print('PROGRESS', len(seen), '/', len(expected), rid, 'correct', record['full_call_correct'],
                          'seconds', round(record['seconds'], 2), flush=True)
        status = 'complete'
    except BaseException:
        status = 'interrupted_or_failed'
        raise
    finally:
        state()
    print('FINISHED', status, len(seen), '/', len(expected), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='mode', required=True)
    sub.add_parser('freeze')
    p = sub.add_parser('run')
    p.add_argument('--model', required=True, choices=['llada', 'dream'])
    p.add_argument('--gpu', type=int, default=0)
    p.add_argument('--trace', default='main')
    p.add_argument('--shard-index', type=int, required=True, choices=range(SHARDS_PER_MODEL))
    p.add_argument('--expect-gpu', default='')
    p.add_argument('--check', action='store_true')
    a = parser.parse_args()
    if a.mode == 'freeze': return freeze()
    if a.gpu < 0 or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', a.trace): parser.error('Invalid GPU or trace')
    run(a)


if __name__ == '__main__':
    main()
