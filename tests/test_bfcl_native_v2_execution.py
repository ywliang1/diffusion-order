import json
import os

import pytest

from experiments.bfcl.final_stage.native_v2 import common, launch


def test_eight_worker_partition_balances_questions_and_preserves_every_arm(monkeypatch, tmp_path):
    data = [dict(id=f'{category}_{i:03d}', category=category, source_group=f'{category}-g{i}')
            for category, count in zip(common.CATEGORIES, (10, 10, 30)) for i in range(count)]
    (tmp_path/'dev.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in data))
    monkeypatch.setattr(common, 'OUT', tmp_path)
    expected_sizes = {'llada': [17, 17, 16], 'dream': [13, 13, 12, 12], 'qwen': [50]}
    total = 0
    for model, sizes in expected_sizes.items():
        partitions = [common.shard_items('dev', model, s) for s in range(common.SHARDS[model])]
        assert [len(p) for p in partitions] == sizes
        ids = [r['id'] for p in partitions for r in p]
        assert len(ids) == len(set(ids)) == 50
        assert set(ids) == {r['id'] for r in data}
        for category in common.CATEGORIES:
            counts = [sum(r['category'] == category for r in p) for p in partitions]
            assert max(counts) - min(counts) <= 1
        total += len(ids) * len(common.arms(model))
    assert sum(common.SHARDS.values()) == 8 and total == 600


@pytest.mark.parametrize('gpus', [[0], [2, 3], list(range(8))])
def test_v2_queues_all_eight_unique_workers_without_sharing_gpu_slots(monkeypatch, tmp_path, gpus):
    out=tmp_path/'out';out.mkdir()
    monkeypatch.setattr(launch, 'OUT', out)
    monkeypatch.setattr(launch, 'ROOT', tmp_path)
    monkeypatch.setattr(launch, 'verify', lambda: {})
    monkeypatch.setattr(launch, 'read_shard', lambda *a: ([], {'pending': None}))
    calls=tmp_path/'calls'
    worker=tmp_path/'worker'
    worker.write_text('''#!/usr/bin/env python3
import fcntl,json,os,sys,time
a=sys.argv
gpu=a[a.index('--gpu')+1]
lock=open(os.environ['NATIVE_V2_QUEUE_DIR']+'/gpu-'+gpu,'a')
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
fd=os.open(os.environ['NATIVE_V2_QUEUE_CALLS'],os.O_WRONLY|os.O_CREAT|os.O_APPEND,0o600)
os.write(fd,(json.dumps(a[1:])+'\\n').encode());os.close(fd)
time.sleep(.03)
''')
    worker.chmod(0o755)
    monkeypatch.setenv('NATIVE_V2_QUEUE_DIR',str(tmp_path))
    monkeypatch.setenv('NATIVE_V2_QUEUE_CALLS',str(calls))
    monkeypatch.setattr(launch.sys,'executable',str(worker))
    launch.launch(gpus)
    data=[json.loads(line) for line in calls.read_text().splitlines()]
    get=lambda a,k:a[a.index(k)+1]
    expected={('llada',0),('llada',1),('llada',2),('dream',0),('dream',1),('dream',2),('dream',3),('qwen',0)}
    assert len(data)==8 and {(get(a,'--model'),int(get(a,'--shard'))) for a in data}==expected
    assert {int(get(a,'--gpu')) for a in data}<=set(gpus)
    assert all('experiments.bfcl.final_stage.native_v2.run' in a for a in data)
