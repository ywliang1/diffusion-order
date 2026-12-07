from argparse import Namespace
import json
from pathlib import Path

import numpy as np
import pytest
import torch

from experiments.bfcl.final_stage.native_main import common, launch, prepare, run
from experiments.bfcl.final_stage.native_main.analyze import outcome_vectors
from experiments.bfcl.final_stage.native_main.stats import bootstrap_means, estimate, exact_paired_p


def test_main_partition_covers_200_sources_and_all_2400_completions(monkeypatch, tmp_path):
    data = [dict(id=f'{c}_{i:03d}', category=c, source_group=f'{c}-g{i}')
            for c, n in zip(common.CATEGORIES, (50, 50, 100)) for i in range(n)]
    (tmp_path/'test.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in data))
    monkeypatch.setattr(common, 'OUT', tmp_path)
    sizes = {'llada': [67, 67, 66], 'dream': [50]*4, 'qwen': [200]}
    total = 0
    for model in common.MODELS:
        parts = [common.shard_items('test', model, s) for s in range(common.SHARDS[model])]
        assert [len(x) for x in parts] == sizes[model]
        ids = [r['id'] for part in parts for r in part]
        assert len(ids) == len(set(ids)) == 200
        assert set(ids) == {r['id'] for r in data}
        for category in common.CATEGORIES:
            counts = [sum(r['category'] == category for r in part) for part in parts]
            assert max(counts)-min(counts) <= 1
        total += len(ids)*len(common.arms(model))
    assert total == 2400 and sum(common.SHARDS.values()) == 8


def test_main_rejects_development_before_gpu_work(monkeypatch):
    monkeypatch.setattr(run, 'preflight', lambda *a: pytest.fail('Reached GPU'))
    with pytest.raises(RuntimeError, match='held-out split'):
        run.run(Namespace(split='dev'))


@pytest.mark.parametrize('changed', ['data', 'code'])
def test_main_verify_rejects_changed_scientific_identity(monkeypatch, tmp_path, changed):
    monkeypatch.setattr(prepare, 'OUT', tmp_path)
    monkeypatch.setattr(prepare, 'code_hashes', lambda: {'code': 'original'})
    monkeypatch.setattr(prepare, 'snapshot', lambda m: common.REVISIONS[m])
    data = tmp_path/'test.jsonl'; data.write_text('original')
    freeze = dict(code_sha256={'code': 'original'}, data_sha256={'test.jsonl': common.sha(data)},
                  models=common.REVISIONS, config=prepare.CONFIG)
    (tmp_path/'freeze.json').write_text(json.dumps(freeze))
    prepare.verify()
    if changed == 'data': data.write_text('changed')
    else: monkeypatch.setattr(prepare, 'code_hashes', lambda: {'code': 'changed'})
    with pytest.raises(RuntimeError, match='changed'):
        prepare.verify()


def test_main_cannot_prepare_after_unfrozen_generation(monkeypatch, tmp_path):
    from experiments.bfcl.final_stage.native_v2 import run as parent_run
    monkeypatch.setattr(parent_run, 'verify', lambda: {})
    monkeypatch.setattr(prepare, 'OUT', tmp_path)
    monkeypatch.setattr(prepare, 'sha', lambda p: prepare.PARENT_FREEZE)
    (tmp_path/'traces').mkdir()
    (tmp_path/'traces/test-any.jsonl').write_text('a saved prediction')
    with pytest.raises(RuntimeError, match='after held-out generation'):
        prepare.prepare()


def test_main_scoring_rejects_partial_grid_before_opening_answers(monkeypatch, tmp_path):
    from experiments.bfcl.final_stage.native_main import evaluate
    monkeypatch.setattr(evaluate, 'check_environment', lambda: tmp_path/'nonexistent-package')
    def records(split, model, require_complete):
        assert split == 'test' and require_complete
        if model == 'llada': return [{}]*1000
        raise RuntimeError('Incomplete Dream')
    monkeypatch.setattr(run, 'validate_trace', records)
    with pytest.raises(RuntimeError, match='Incomplete Dream'):
        evaluate.score()


def toy_grid():
    items = {str(i): dict(id=str(i), category=c, source_group=f'g{i}')
             for i, c in enumerate(common.CATEGORIES)}
    data = []
    for m in common.MODELS:
        for i, item in items.items():
            for fmt, pol in common.arms(m):
                correct = pol in ('NPF', 'AR') or (pol == 'CF' and i == '0')
                data.append(dict(model=m, item_id=i, category=item['category'], source_group=item['source_group'],
                    format=fmt, policy=pol, correct=correct,
                    official_pipeline_correct=False if fmt == 'json' else correct))
    return items, data


def test_main_vectors_keep_pairs_and_both_json_routes():
    items, data = toy_grid()
    ids, values, desc = outcome_vectors(data, items)
    assert ids == ['0', '1', '2']
    assert np.array_equal(values['llada/python/NPF-L2R'], [1, 1, 1])
    assert np.array_equal(values['llada/python/NPF-CF'], [0, 1, 1])
    assert np.array_equal(values['llada/json/CF/correct'], [1, 0, 0])
    assert np.array_equal(values['llada/json/CF/official_pipeline_correct'], [0, 0, 0])
    assert sum(d['primary'] for d in desc.values()) == 6
    d = desc['llada/python/NPF-CF']
    assert d['wins'] == 2 and d['losses'] == 0 and d['p_bonferroni'] == 1


@pytest.mark.parametrize('fault', ['missing', 'duplicate', 'source'])
def test_main_vectors_reject_incomplete_or_misidentified_scores(fault):
    items, data = toy_grid()
    if fault == 'missing': data.pop()
    elif fault == 'duplicate': data.append(dict(data[0]))
    else: data[0]['source_group'] = 'wrong-source'
    with pytest.raises(RuntimeError): outcome_vectors(data, items)


@pytest.mark.parametrize('wins,losses,expected', [(0, 0, 1.), (5, 0, .0625), (0, 6, .03125), (4, 1, .375), (3, 3, 1.)])
def test_exact_paired_tests_known_binomial_cases(wins, losses, expected):
    assert exact_paired_p(wins, losses) == expected
    assert exact_paired_p(losses, wins) == expected


def test_source_bootstrap_preserves_strata_and_paired_algebra():
    a, b = np.array([1., 1., 0., 0.]), np.array([0., 1., 0., 1.])
    values = np.column_stack([a, b, a-b])
    center, boot = bootstrap_means(values, ['a', 'a', 'b', 'b'], 500, 17)
    assert np.all(boot[:, 0] == .5)  # Fixed counts within strata, not pooled sampling.
    assert np.allclose(boot[:, 2], boot[:, 0]-boot[:, 1])
    assert np.array_equal(center, [.5, .5, 0.])
    assert np.array_equal(boot, bootstrap_means(values, ['a', 'a', 'b', 'b'], 500, 17)[1])
    r = estimate(center[2], boot[:, 2], primary=True)
    assert r['adjusted_coverage'] == pytest.approx(1-.05/6)
    assert r['ci_bonferroni'][0] <= r['ci95'][0] <= r['ci95'][1] <= r['ci_bonferroni'][1]


def test_main_decoder_is_byte_identical_to_completed_development():
    folder = Path(run.__file__).parent
    assert (folder/'decode.py').read_bytes() == (folder.parent/'native_v2/decode.py').read_bytes()


def test_main_resume_moves_gpu_and_preserves_saved_output_history(monkeypatch, tmp_path):
    monkeypatch.setattr(run, 'OUT', tmp_path)
    monkeypatch.setattr(run, 'preflight', lambda *a: None)
    monkeypatch.setattr(run, 'verify', lambda: dict(config={}))
    (tmp_path/'freeze.json').write_text('{}')
    monkeypatch.setattr(run, 'read_shard', lambda *a: ([dict(run_id='saved')], {'saved': None, 'new': None}))
    def fail(*a): raise RuntimeError('deliberate load failure')
    monkeypatch.setattr(run, 'load_bundle', fail)
    (tmp_path/'traces').mkdir()
    contract = dict(split='test', model='dream', shard=0, shards=4,
        freeze_sha256=run.sha(tmp_path/'freeze.json'), expected=2)
    path = tmp_path/'traces'/f'{run.stem("test", "dream", 0)}.state.json'
    path.write_text(json.dumps(dict(contract=contract, attempts=[dict(gpu=4, saved_after=1)])))
    with pytest.raises(RuntimeError, match='deliberate'):
        run.run(Namespace(split='test', model='dream', shard=0, gpu=2, check=False))
    state = json.loads(path.read_text())
    assert state['contract'] == contract and state['completed'] == 1
    assert [a['gpu'] for a in state['attempts']] == [4, 2]
    assert state['status'] == 'interrupted_or_failed'


def test_all_eight_preflight_routes_without_cuda_or_model_loading(monkeypatch):
    monkeypatch.setattr(run, 'verify', lambda: {})
    monkeypatch.setattr(run, 'snapshot', lambda m: common.REVISIONS[m])
    monkeypatch.setattr(torch.cuda, 'is_available', lambda: True)
    monkeypatch.setattr(torch.cuda, 'device_count', lambda: 8)
    monkeypatch.setattr(torch.cuda, 'is_bf16_supported', lambda **kwargs: True)
    monkeypatch.setattr(torch.cuda, 'get_device_name', lambda g: 'mock NVIDIA RTX A6000')
    devices = []
    monkeypatch.setattr(torch.cuda, 'set_device', devices.append)
    monkeypatch.setattr(run, 'load_bundle', lambda *a: pytest.fail('Loaded model during preflight'))
    jobs = [(m, s) for m in common.MODELS for s in range(common.SHARDS[m])]
    for gpu, (model, shard) in enumerate(jobs):
        run.run(Namespace(split='test', model=model, shard=shard, gpu=gpu, check=True))
    assert devices == list(range(8))


@pytest.mark.parametrize('gpus', [[0], [2, 3], list(range(8))])
def test_main_queue_schedules_all_workers_without_gpu_collisions(monkeypatch, tmp_path, gpus):
    out = tmp_path/'out'; out.mkdir()
    monkeypatch.setattr(launch, 'OUT', out)
    monkeypatch.setattr(launch, 'ROOT', tmp_path)
    monkeypatch.setattr(launch, 'verify', lambda: {})
    monkeypatch.setattr(launch, 'read_shard', lambda *a: ([], {'pending': None}))
    worker, calls = tmp_path/'worker', tmp_path/'calls'
    worker.write_text('''#!/usr/bin/env python3
import fcntl,json,os,sys,time
a=sys.argv
gpu=a[a.index('--gpu')+1]
lock=open(os.environ['BFCL_MAIN_QUEUE_DIR']+'/gpu-'+gpu,'a')
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
fd=os.open(os.environ['BFCL_MAIN_QUEUE_CALLS'],os.O_WRONLY|os.O_CREAT|os.O_APPEND,0o600)
os.write(fd,(json.dumps(a[1:])+'\\n').encode());os.close(fd)
time.sleep(.03)
''')
    worker.chmod(0o755)
    monkeypatch.setenv('BFCL_MAIN_QUEUE_DIR', str(tmp_path))
    monkeypatch.setenv('BFCL_MAIN_QUEUE_CALLS', str(calls))
    monkeypatch.setattr(launch.sys, 'executable', str(worker))
    launch.launch(gpus)
    data = [json.loads(x) for x in calls.read_text().splitlines()]
    get = lambda a, k: a[a.index(k)+1]
    assert len(data) == 8
    assert {(get(a, '--model'), int(get(a, '--shard'))) for a in data} == {
        (m, s) for m in common.MODELS for s in range(common.SHARDS[m])}
    assert {int(get(a, '--gpu')) for a in data} <= set(gpus)
    assert all('experiments.bfcl.final_stage.native_main.run' in a for a in data)
