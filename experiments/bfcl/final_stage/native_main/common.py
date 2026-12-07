"""Isolated native BFCL experiment paths and immutable artifact helpers."""
import hashlib
import json
from pathlib import Path

from experiments.bfcl.inventory import rows

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / 'results/bfcl_final/native_main_v1'
SEED = 1299201
CATEGORIES = ('simple_python', 'live_simple', 'live_multiple')
FORMATS = ('python', 'json')
POLICIES = {'python': ('CF', 'L2R', 'NPF'), 'json': ('CF', 'L2R')}
MODELS = ('llada', 'dream', 'qwen')
SHARDS = {'llada': 3, 'dream': 4, 'qwen': 1}
REVISIONS = {
    'llada': '08b83a6feb34df1a6011b80c3c00c7563e963b07',
    'dream': '05334cb9faaf763692dcf9d8737c642be2b2a6ae',
    'qwen': 'a09a35458c702b33eeacc393d103063234e8bc28',
}
WEIGHTS = {'llada': 'LLaDA-8B-Instruct', 'dream': 'Dream-v0-Instruct-7B', 'qwen': 'Qwen2.5-7B-Instruct'}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'))


def save(name, value, jsonl=False):
    OUT.mkdir(parents=True, exist_ok=True)
    text = ''.join(json.dumps(v, ensure_ascii=False) + '\n' for v in value) if jsonl else json.dumps(value, indent=2, ensure_ascii=False) + '\n'
    p = OUT / name
    if p.exists() and p.read_text() != text:
        raise RuntimeError(f'Refusing changed native artifact: {p}; use a versioned amendment')
    p.write_text(text)


def weights(model):
    return ROOT / 'weights' / WEIGHTS[model]


def snapshot(model):
    p = weights(model) / '.cache/huggingface/download/config.json.metadata'
    return p.read_text().splitlines()[0].strip()


def arms(model):
    return [(f, 'AR') for f in FORMATS] if model == 'qwen' else [(f, o) for f in FORMATS for o in POLICIES[f]]


def shard_items(split, model, shard):
    data = rows(OUT / f'{split}.jsonl')
    selected = []
    offset = 0
    for category in CATEGORIES:
        members = sorted((r for r in data if r['category'] == category), key=lambda r: r['id'])
        selected.extend(r for i, r in enumerate(members) if (i + offset) % SHARDS[model] == shard)
        offset += len(members)
    return sorted(selected, key=lambda r: r['id'])
