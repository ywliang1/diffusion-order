"""Frozen native BFCL held-out runner; device assignment is portable on resume."""
import argparse
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import re
import socket
import time

from .common import (MODELS, OUT, ROOT, SEED, SHARDS, REVISIONS, arms, canonical,
                     rows, save, sha, shard_items, snapshot, weights)


from .prepare import freeze, verify


def stem(split, model, shard):
    return f'{split}-{model}-shard{shard:02d}of{SHARDS[model]:02d}'


def expected_runs(split, model, shard):
    return {f'{split}/{model}/{r["id"]}/{fmt}/{policy}': (r, fmt, policy)
            for r in shard_items(split, model, shard) for fmt, policy in arms(model)}


def read_shard(split, model, shard):
    frozen = verify()
    controls = json.loads((OUT / 'stop_token_audit.json').read_text())[model]
    expected = expected_runs(split, model, shard)
    path = OUT / 'traces' / f'{stem(split, model, shard)}.jsonl'
    found = rows(path) if path.exists() and path.stat().st_size else []
    seen = set()
    for r in found:
        if r['run_id'] in seen or r['run_id'] not in expected: raise RuntimeError('Duplicate or unknown native run')
        seen.add(r['run_id'])
        item, fmt, policy = expected[r['run_id']]
        assert (r['item_id'], r['category'], r['source_group'], r['format'], r['policy']) == (item['id'], item['category'], item['source_group'], fmt, policy)
        assert r['split'] == split and r['model'] == model
        assert r['native_entry_sha256'] == item['native_entry_sha256']
        assert r['freeze_sha256'] == sha(OUT / 'freeze.json')
        assert r['meta']['model_revision'] == frozen['models'][model]
        assert r['meta']['end_token_ids'] == controls['end_ids']
        assert r['output_canvas_tokens'] == frozen['config']['output_tokens']
        end_ids = set(r['meta']['end_token_ids'])
        end = next((i for i, token in enumerate(r['output_ids']) if token in end_ids), len(r['output_ids']))
        assert r['eos_position'] == end and r['eos_found'] == (end < len(r['output_ids']))
        if model != 'qwen':
            assert r['meta']['mask_token_id'] == controls['mask_id']
            length = r['output_canvas_tokens']
            assert r['forward_passes'] == len(r['steps']) == len(r['output_ids']) == length
            assert [s['step'] for s in r['steps']] == list(range(length))
            assert {s['position'] for s in r['steps']} == set(range(length))
            assert all(r['output_ids'][s['position']] == s['token_id'] for s in r['steps'])
            assert r['meta']['mask_token_id'] not in r['output_ids']
            if policy == 'L2R': assert [s['position'] for s in r['steps']] == list(range(length))
            if policy == 'NPF':
                boundary = r['prefix_transition']
                end = boundary['after_step'] + 1 if boundary else length
                assert [s['position'] for s in r['steps'][:end]] == list(range(end))
                assert all(s['phase'] == 'CF' for s in r['steps'][end:])
    return found, expected


def validate_trace(split, model, require_complete=False):
    all_rows = []
    for shard in range(SHARDS[model]):
        found, expected = read_shard(split, model, shard)
        if require_complete:
            if len(found) != len(expected): raise RuntimeError(f'Incomplete native {model}/{shard}')
            state = json.loads((OUT / 'traces' / f'{stem(split, model, shard)}.state.json').read_text())
            assert state['status'] == 'complete' and state['completed'] == len(found)
            assert state['contract'] == dict(split=split, model=model, shard=shard,
                shards=SHARDS[model], freeze_sha256=sha(OUT/'freeze.json'), expected=len(expected))
        all_rows.extend(found)
    return all_rows


def preflight(model, gpu):
    import torch
    verify()
    if snapshot(model) != REVISIONS[model]: raise RuntimeError('Pinned native model revision changed')
    if not torch.cuda.is_available() or gpu < 0 or gpu >= torch.cuda.device_count(): raise RuntimeError(f'CUDA device {gpu} unavailable')
    torch.cuda.set_device(gpu)
    if not torch.cuda.is_bf16_supported(including_emulation=False): raise RuntimeError('Native bf16 required')
    print('PREFLIGHT', model, gpu, torch.cuda.get_device_name(gpu), flush=True)


def load_bundle(model, gpu):
    if model != 'qwen':
        from dlm.models import load
        return load(model, gpu)
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from dlm.models import Bundle, environment
    tok = AutoTokenizer.from_pretrained(weights(model), use_fast=True, trust_remote_code=True)
    lm = AutoModelForCausalLM.from_pretrained(weights(model), torch_dtype=torch.bfloat16,
        device_map=f'cuda:{gpu}', local_files_only=True).eval()
    ends = lm.generation_config.eos_token_id
    ends = (ends,) if isinstance(ends, int) else tuple(ends)
    return Bundle(model, lm, tok, -1, ends, f'cuda:{gpu}', dict(environment(gpu=gpu), model='qwen', model_revision=REVISIONS['qwen']))


def ar_decode(bundle, prompt, length):
    import torch
    from .decode import crop
    x = torch.tensor([prompt], device=bundle.device)
    with torch.inference_mode():
        y = bundle.model.generate(input_ids=x, attention_mask=torch.ones_like(x), max_new_tokens=length, do_sample=False,
            use_cache=True, eos_token_id=list(bundle.end_ids), pad_token_id=bundle.tok.pad_token_id)
    ids = y[0, len(prompt):].tolist()
    visible, pos, ended = crop(ids, bundle.end_ids)
    return dict(text=bundle.tok.decode(visible, skip_special_tokens=False),
        raw_text=bundle.tok.decode(ids, skip_special_tokens=False), output_ids=ids,
        steps=None, forward_passes=None, cached_autoregressive_reference=True,
        eos_found=ended, eos_position=pos, prefix_transition=None,
        prompt_tokens=len(prompt), output_canvas_tokens=length)


def atomic_state(path, value):
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(value, indent=2) + '\n')
    tmp.replace(path)


def run(a):
    if a.split != 'test': raise RuntimeError('This runner accepts only the frozen native held-out split')
    preflight(a.model, a.gpu)
    if a.check: return
    folder = OUT / 'traces'
    folder.mkdir(exist_ok=True)
    label = stem(a.split, a.model, a.shard)
    with (folder / f'{label}.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        found, expected = read_shard(a.split, a.model, a.shard)
        config = verify()['config']
        contract = dict(split=a.split, model=a.model, shard=a.shard, shards=SHARDS[a.model],
            freeze_sha256=sha(OUT/'freeze.json'), expected=len(expected))
        state_path = folder / f'{label}.state.json'
        prior = json.loads(state_path.read_text()) if state_path.exists() else None
        if prior and prior['contract'] != contract: raise RuntimeError('Scientific resume contract differs')
        if found and prior is None: raise RuntimeError('Saved predictions lack their scientific resume state')
        attempts = prior.get('attempts', []) if prior else []
        seen = {r['run_id'] for r in found}
        if len(seen) == len(expected):
            atomic_state(state_path, dict(status='complete', completed=len(seen), contract=contract, attempts=attempts))
            print('ALREADY COMPLETE', label, len(seen), flush=True)
            return
        attempts.append(dict(started_at_utc=datetime.now(timezone.utc).isoformat(),
            gpu=a.gpu, host=socket.gethostname(), visible_devices=os.environ.get('CUDA_VISIBLE_DEVICES'),
            saved_before=len(seen)))
        status, tick = 'loading', time.monotonic()
        def state():
            attempts[-1].update(seconds=time.monotonic()-tick, saved_after=len(seen))
            atomic_state(state_path, dict(status=status, completed=len(seen), contract=contract, attempts=attempts))
        state()
        try:
            import torch
            from .decode import diffusion
            torch.set_num_threads(8)
            torch.manual_seed(SEED)
            bundle = load_bundle(a.model, a.gpu)
            attempts[-1].update(gpu_name=torch.cuda.get_device_name(a.gpu))
            status = 'running'
            state()
            with (folder / f'{label}.jsonl').open('a', buffering=1) as stream:
                for rid, (item, fmt, policy) in expected.items():
                    if rid in seen: continue
                    prompt = bundle.tok.apply_chat_template(item['messages'][fmt], tokenize=True, add_generation_prompt=True)
                    assert len(prompt) + config['output_tokens'] <= config['context_limit']
                    seed = int(__import__('hashlib').sha256(f'{SEED}/{item["id"]}/{fmt}'.encode()).hexdigest()[:16], 16)
                    start = time.monotonic()
                    result = ar_decode(bundle, prompt, config['output_tokens']) if a.model == 'qwen' else diffusion(bundle, prompt, config['output_tokens'], policy, seed)
                    record = dict(run_id=rid, split=a.split, model=a.model, item_id=item['id'],
                        category=item['category'], task=item['task'], source_group=item['source_group'],
                        native_entry_sha256=item['native_entry_sha256'], format=fmt, policy=policy,
                        freeze_sha256=contract['freeze_sha256'], seconds=time.monotonic()-start,
                        meta=dict(bundle.meta, dtype='bfloat16', device=f'cuda:{a.gpu}',
                            visible_devices=os.environ.get('CUDA_VISIBLE_DEVICES'), attempt=len(attempts),
                            mask_token_id=bundle.mask_id, end_token_ids=list(bundle.end_ids)), **result)
                    stream.write(json.dumps(record) + '\n')
                    seen.add(rid)
                    state()
                    print('PROGRESS', label, len(seen), '/', len(expected), item['id'], fmt, policy,
                          'seconds', round(record['seconds'], 2), flush=True)
            status = 'complete'
        except BaseException:
            status = 'interrupted_or_failed'
            raise
        finally:
            state()
        print('FINISHED', label, len(seen), '/', len(expected), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='mode', required=True)
    sub.add_parser('freeze')
    p = sub.add_parser('run')
    p.add_argument('--split', default='test', choices=['test'])
    p.add_argument('--model', choices=MODELS, required=True)
    p.add_argument('--shard', type=int, default=0)
    p.add_argument('--gpu', type=int, default=0)
    p.add_argument('--check', action='store_true')
    a = parser.parse_args()
    if a.mode == 'freeze': freeze()
    else:
        if not 0 <= a.shard < SHARDS[a.model]: parser.error('Invalid shard')
        run(a)
