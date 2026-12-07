from argparse import Namespace
from copy import deepcopy
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest
import torch

from experiments.bfcl.final_stage.native.decode import diffusion, prefix_boundary
from experiments.bfcl.final_stage.native.prepare import group_entries
from experiments.bfcl.final_stage.native.reference import annotation_defects, render
from experiments.bfcl.final_stage.native.score import json_calls


def test_json_reader_preserves_valid_nested_native_arguments():
    text = '```json\n[{"function":"uber.eat.order","parameters":{"items":[{"item_id":"burger","quantity":5}]}}]\n```'
    assert json_calls(text) == [{'uber.eat.order': {'items': [{'item_id': 'burger', 'quantity': 5}]}}]


@pytest.mark.parametrize('text', ['[{"function":"a","function":"b","parameters":{}}]',
    '[{"function":"a","parameters":{"x":NaN}}]',
    'extra text [{"function":"a","parameters":{}}]', '{"function":"a","parameters":{}}'])
def test_json_reader_rejects_repairs_and_ambiguous_serialization(text):
    with pytest.raises((ValueError, TypeError)): json_calls(text)


class Tokens:
    pieces = {0: '<mask>', 1: '[', 2: 'unknown_name', 3: '(x=', 4: '1', 5: ')]', 6: '<eos>'}
    def decode(self, ids, skip_special_tokens=False):
        return ''.join(self.pieces.get(i, '?') for i in ids)


class FixedModel:
    def __init__(self, targets, strengths):
        self.targets, self.strengths, self.calls = targets, strengths, 0
    def __call__(self, input_ids, use_cache):
        assert use_cache is False
        self.calls += 1
        z = torch.full((1, input_ids.shape[1], 16), -3.)
        for i, (target, strength) in enumerate(zip(self.targets, self.strengths)):
            z[0, i + 1, target] = strength
            z[0, i + 1, 0] = 100.  # Mask must still be excluded.
        return SimpleNamespace(logits=z)


def bundle(targets=None, strengths=None):
    targets = targets or [1, 2, 3, 4, 5, 6]
    strengths = strengths or list(range(1, len(targets) + 1))
    model = FixedModel(targets, strengths)
    return SimpleNamespace(model=model, tok=Tokens(), mask_id=0, end_ids=(6,), device='cpu', shifted=False)


def test_l2r_generates_the_whole_response_and_fills_after_eos():
    b = bundle([1, 6, 2, 3], [1, 9, 2, 3])
    r = diffusion(b, [15], 4, 'L2R', 7)
    assert r['forward_passes'] == b.model.calls == 4
    assert [s['position'] for s in r['steps']] == [0, 1, 2, 3]
    assert r['text'] == '[' and r['eos_position'] == 1
    assert 0 not in r['output_ids']


def test_cf_does_not_stop_at_an_early_eos_commit():
    b = bundle([1, 6, 2, 3], [1, 9, 2, 3])
    r = diffusion(b, [15], 4, 'CF', 7)
    assert r['steps'][0]['position'] == 1 and r['first_eos_commit_step'] == 0
    assert r['forward_passes'] == b.model.calls == 4
    assert {s['position'] for s in r['steps']} == {0, 1, 2, 3}


def test_npf_uses_predicted_name_then_cf_and_logs_token_spill():
    b = bundle()
    r = diffusion(b, [15], 6, 'NPF', 7)
    assert [s['position'] for s in r['steps'][:3]] == [0, 1, 2]
    assert r['prefix_transition']['predicted_name'] == 'unknown_name'
    assert r['prefix_transition']['argument_spill_characters'] == 2
    assert r['steps'][3]['position'] == 5 and r['steps'][3]['phase'] == 'CF'
    assert r['text'] == '[unknown_name(x=1)]'


def test_npf_uses_joint_token_decoding_for_the_boundary():
    b = bundle([1, 2, 4, 5, 6])
    class JointTokens(Tokens):
        def decode(self, ids, skip_special_tokens=False):
            if len(ids) >= 2 and ids[:2] == [1, 2]:
                return '[f(' + super().decode(ids[2:], skip_special_tokens)
            return 'incomplete'
    b.tok = JointTokens()
    r = diffusion(b, [15], 5, 'NPF', 7)
    assert r['prefix_transition']['after_step'] == 1
    assert r['prefix_transition']['predicted_name'] == 'f'


def test_npf_without_a_recognizable_call_falls_back_to_full_l2r():
    b = bundle([2, 4, 6])
    r = diffusion(b, [15], 3, 'NPF', 7)
    assert r['prefix_transition'] is None
    assert [s['position'] for s in r['steps']] == [0, 1, 2]


@pytest.mark.parametrize('text,name', [('[uber.eat.order(', 'uber.eat.order'),
    ('```python\n[foo(', 'foo'), (' [a.b(x=', 'a.b')])
def test_prefix_recognizes_native_qualified_names(text, name):
    assert prefix_boundary(text)['predicted_name'] == name


@pytest.mark.parametrize('text', ['for(', 'an explanation: [f(', '[f', '["function"'])
def test_prefix_does_not_invent_a_boundary(text):
    assert prefix_boundary(text) is None


def test_reference_materializes_nested_alternatives_without_changing_answers():
    docs = [dict(name='shop.order', parameters=dict(type='dict', required=['items'], properties=dict(
        items=dict(type='array', items=dict(type='dict', properties=dict(quantity=dict(type='integer')))))))]
    gt = [{'shop.order': {'items': [[{'quantity': [5]}]]}}]
    before = deepcopy(gt)
    rendered = render(gt, docs)
    assert json.loads(rendered['json'])[0]['parameters']['items'] == [{'quantity': 5}]
    assert 'quantity\': 5' in rendered['python']
    assert gt == before


def test_bad_native_answer_key_is_flagged_and_never_rewritten():
    docs = [dict(name='record', parameters=dict(type='dict', required=['items'], properties=dict(items=dict(type='array'))))]
    gt = [{'record': {'items': []}}]
    before = deepcopy(gt)
    assert annotation_defects(gt, docs)[0]['required']
    assert json.loads(render(gt, docs)['json'])[0]['parameters']['items'] == []
    assert gt == before


def test_source_grouping_catches_toolset_and_request_variants():
    def entry(i, text, name):
        return dict(id=i, question=[[dict(role='user', content=text)]], function=[dict(name=name, description=name)])
    entries = {
        'simple_python_1': ('simple_python', entry('simple_python_1', "Get account 'one' 3", 'a')),
        'simple_python_2': ('simple_python', entry('simple_python_2', 'A completely different request', 'a')),
        'live_simple_0-7-0': ('live_simple', entry('live_simple_0-7-0', "Get account 'two' 9", 'b')),
        'live_simple_1-7-1': ('live_simple', entry('live_simple_1-7-1', 'Another intent entirely', 'c')),
        'live_multiple_0-7-0': ('live_multiple', entry('live_multiple_0-7-0', 'Separate category-local source', 'd')),
    }
    groups = group_entries(entries)
    assert len({groups[i] for i in list(entries)[:4]}) == 1
    assert groups['live_multiple_0-7-0'] != groups['simple_python_1']
    assert group_entries(dict(reversed(list(entries.items())))) == groups


def test_native_main_generation_is_disabled_before_its_own_freeze(monkeypatch):
    from experiments.bfcl.final_stage.native import run
    monkeypatch.setattr(run, 'preflight', lambda *a: (_ for _ in ()).throw(AssertionError('must not reach GPU')))
    with pytest.raises(RuntimeError, match='Main native generation is disabled'):
        run.run(Namespace(split='test'))


def test_native_resume_accepts_new_gpu_and_preserves_execution_history(monkeypatch, tmp_path):
    from experiments.bfcl.final_stage.native import run
    monkeypatch.setattr(run, 'OUT', tmp_path)
    monkeypatch.setattr(run, 'preflight', lambda *a: None)
    monkeypatch.setattr(run, 'verify', lambda: dict(config={}))
    (tmp_path/'dev_freeze.json').write_text('{}')
    monkeypatch.setattr(run, 'read_shard', lambda *a: ([dict(run_id='saved')], {'saved': None, 'new': None}))
    def fail(*a): raise RuntimeError('deliberate load failure')
    monkeypatch.setattr(run, 'load_bundle', fail)
    (tmp_path/'traces').mkdir()
    contract = dict(split='dev', model='dream', shard=0, shards=3,
        freeze_sha256=run.sha(tmp_path/'dev_freeze.json'), expected=2)
    state = tmp_path/'traces'/f'{run.stem("dev", "dream", 0)}.state.json'
    state.write_text(json.dumps(dict(contract=contract, attempts=[dict(gpu=4, saved_after=1)])))
    with pytest.raises(RuntimeError, match='deliberate'):
        run.run(Namespace(split='dev', model='dream', shard=0, gpu=2, check=False))
    result = json.loads(state.read_text())
    assert result['contract'] == contract and result['completed'] == 1
    assert [a['gpu'] for a in result['attempts']] == [4, 2]


@pytest.mark.parametrize('gpus', [[2], [2, 3]])
def test_native_queue_runs_fixed_shards_on_one_or_two_gpus(monkeypatch, tmp_path, gpus):
    from experiments.bfcl.final_stage.native import launch
    out = tmp_path/'out'; out.mkdir()
    monkeypatch.setattr(launch, 'OUT', out)
    monkeypatch.setattr(launch, 'ROOT', tmp_path)
    monkeypatch.setattr(launch, 'verify', lambda: {})
    monkeypatch.setattr(launch, 'read_shard', lambda *a: ([], {'one': None}))
    fake = tmp_path/'worker'
    calls = tmp_path/'calls'
    fake.write_text('''#!/usr/bin/env python3
import fcntl,json,os,sys,time
a=sys.argv
gpu=a[a.index('--gpu')+1]
lock=open(os.environ['NATIVE_QUEUE_DIR']+'/gpu-'+gpu,'a')
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
fd=os.open(os.environ['NATIVE_QUEUE_CALLS'],os.O_WRONLY|os.O_CREAT|os.O_APPEND,0o600)
os.write(fd,(json.dumps(a[1:])+'\\n').encode());os.close(fd)
time.sleep(.03)
''')
    fake.chmod(0o755)
    monkeypatch.setenv('NATIVE_QUEUE_CALLS', str(calls))
    monkeypatch.setenv('NATIVE_QUEUE_DIR', str(tmp_path))
    monkeypatch.setattr(launch.sys, 'executable', str(fake))
    launch.launch(gpus)
    data = [json.loads(line) for line in calls.read_text().splitlines()]
    get = lambda a, k: a[a.index(k)+1]
    assert len(data) == 7
    assert {(get(a,'--model'), int(get(a,'--shard'))) for a in data} == {
        ('llada',0),('llada',1),('llada',2),('dream',0),('dream',1),('dream',2),('qwen',0)}
    assert {int(get(a,'--gpu')) for a in data} <= set(gpus)
