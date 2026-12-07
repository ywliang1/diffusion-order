from argparse import Namespace
from collections import Counter
import fcntl
import json
import os
from pathlib import Path
import shlex
import string
import subprocess

import numpy as np
import pytest

from experiments.bfcl.final_stage.main import prepare, run
from experiments.bfcl.final_stage.main.analyze import source_statistics
from experiments.bfcl.final_stage.main.stats import bootstrap_means, interval


def args():
    return Namespace(mode='run', model='llada', gpu=0, shard_index=0, trace='unit', expect_gpu='', check=False)


def test_main_sources_are_fresh_and_every_shard_covers_all_position_strata():
    pool = ['AA' + a + b for a in string.ascii_uppercase for b in string.ascii_uppercase][:256]
    ids = list(range(16)) + list(range(392, 400))
    sources = [prepare.make_source(i, pool) for i in ids]
    assert all(s['split'] == 'test' and s['source_id'].startswith('main1-test-') for s in sources)
    assert len({prepare.canonical(s['state']) for s in sources}) == len(ids)
    assert sources[0] == prepare.make_source(0, pool)
    # Check the full assignment independently of state generation cost.
    stubs = [dict(source_id=f'main1-test-n32-s{i:04d}', position_stratum=i % 8) for i in range(400)]
    assert Counter(run.source_shard(s) for s in stubs) == {0: 100, 1: 100, 2: 100, 3: 100}
    for shard in range(4):
        positions = Counter(s['position_stratum'] for s in stubs if run.source_shard(s) == shard)
        assert len(positions) == 8 and set(positions.values()) == {12, 13}


def test_paired_stratified_bootstrap_preserves_source_vectors_and_stratum_weights():
    values = np.array([[0, 0], [0, 0], [1, 1], [1, 1]])
    mean, boot = bootstrap_means(values, [0, 0, 1, 1], 300, 7)
    assert np.array_equal(mean, [.5, .5])
    assert np.all(boot == .5)
    assert np.all(boot[:, 0] - boot[:, 1] == 0)
    assert np.array_equal(boot, bootstrap_means(values, [0, 0, 1, 1], 300, 7)[1])


def test_primary_adjusted_interval_is_at_least_as_wide_as_descriptive_interval():
    r = interval(0., np.linspace(-1, 1, 10001), primary=True)
    assert r['ci97_5_bonferroni'][0] <= r['ci95'][0] < 0
    assert r['ci97_5_bonferroni'][1] >= r['ci95'][1] > 0
    assert not r['positive_adjusted_interval']


def synthetic_grid():
    sources = [dict(source_id='unit-a'), dict(source_id='unit-b')]
    result = {}
    for model in ('llada', 'dream'):
        found = []
        for s in sources:
            for hop in (1, 2):
                for order in ('PF', 'DF', 'CF'):
                    for inp in ('orders_first', 'quotes_first'):
                        for out in ('symbol_first', 'price_first'):
                            correct = not (s['source_id'] == 'unit-a' and hop == 2 and order == 'DF')
                            found.append(dict(source_id=s['source_id'], hop=hop, order=order,
                                input_layout=inp, output_layout=out, dependent_correct=correct, full_call_correct=correct))
        result[model] = found
    return result, sources


def test_primary_interaction_averages_layouts_within_sources():
    found, sources = synthetic_grid()
    vectors, descriptions = source_statistics(found, sources)
    key = 'llada/dependent_correct/interaction'
    assert np.array_equal(vectors[key], [1., 0.]) and descriptions[key]['primary']
    assert not descriptions['llada/full_call_correct/interaction']['primary']
    assert sum(r['primary'] for r in descriptions.values()) == 2
    found['dream'].pop()
    with pytest.raises(AssertionError): source_statistics(found, sources)


def test_model_load_failure_records_failure_atomically(monkeypatch, tmp_path):
    import dlm.models
    monkeypatch.setattr(run, 'OUT', tmp_path)
    (tmp_path / 'freeze.json').write_text('{}')
    monkeypatch.setattr(run, 'preflight', lambda a: None)
    monkeypatch.setattr(run, 'records', lambda *a: ([], {'new-run': None}))
    def fail(*a): raise RuntimeError('deliberate load failure')
    monkeypatch.setattr(dlm.models, 'load', fail)
    with pytest.raises(RuntimeError, match='deliberate'): run.run(args())
    p = tmp_path / 'traces' / (run.trace_stem('llada', 'unit', 0) + '.state.json')
    assert json.loads(p.read_text())['status'] == 'interrupted_or_failed'
    assert not list(p.parent.glob('*.tmp'))


def test_concurrent_writer_is_rejected_before_decoding(monkeypatch, tmp_path):
    monkeypatch.setattr(run, 'OUT', tmp_path)
    (tmp_path / 'traces').mkdir()
    path = tmp_path / 'traces' / (run.trace_stem('llada', 'unit', 0) + '.lock')
    with path.open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(RuntimeError, match='Another process'): run.run(args())


def test_complete_shard_resume_does_not_load_weights(monkeypatch, tmp_path):
    import dlm.models
    monkeypatch.setattr(run, 'OUT', tmp_path)
    (tmp_path / 'freeze.json').write_text('{}')
    monkeypatch.setattr(run, 'preflight', lambda a: None)
    monkeypatch.setattr(run, 'records', lambda *a: ([dict(run_id='done')], {'done': None}))
    def unexpected(*a): raise AssertionError('weights should not be loaded')
    monkeypatch.setattr(dlm.models, 'load', unexpected)
    (tmp_path / 'traces').mkdir()
    settings = {k: v for k, v in vars(args()).items() if k not in ('mode', 'check')}
    contract = dict(settings=settings, freeze_sha256=prepare.sha(tmp_path / 'freeze.json'), expected_rows=1)
    path = tmp_path / 'traces' / (run.trace_stem('llada', 'unit', 0) + '.state.json')
    path.write_text(json.dumps(dict(status='running', total_seconds=12, contract=contract)))
    run.run(args())
    assert json.loads(path.read_text())['status'] == 'complete'


def test_freeze_cannot_be_created_after_predictions(monkeypatch, tmp_path):
    from experiments.bfcl.final_stage.calibration import run as calibration
    monkeypatch.setattr(run, 'OUT', tmp_path)
    monkeypatch.setattr(calibration, 'verify', lambda: {})
    (tmp_path / 'traces').mkdir()
    (tmp_path / 'traces/forbidden.jsonl').write_text('{}\n')
    with pytest.raises(RuntimeError, match='after model outputs'): run.freeze()


def test_eight_gpu_launcher_routes_each_model_shard_once_without_real_gpus(tmp_path):
    original = Path(run.__file__).with_name('run_gpu.sh')
    script = tmp_path / 'experiments/bfcl/final_stage/main/run_gpu.sh'
    script.parent.mkdir(parents=True)
    script.write_text(original.read_text())
    fake = tmp_path / 'fake-python'
    fake.write_text('#!/usr/bin/env bash\nif [[ "$1" == - ]]; then cat > /dev/null; exit 0; fi\nprintf "%s\\n" "$*" >> "$FAKE_GPU_CALLS"\n')
    fake.chmod(0o755)
    calls = tmp_path / 'calls'
    env = dict(os.environ, BFCL_PILOT_PYTHON=str(fake), FAKE_GPU_CALLS=str(calls))
    completed = subprocess.run(['bash', str(script), '--gpus', '7,6,5,4,3,2,1,0'],
        env=env, capture_output=True, text=True, timeout=20)
    assert completed.returncode == 0, completed.stderr
    parsed = [shlex.split(line) for line in calls.read_text().splitlines()]
    actual = {(a[a.index('--model') + 1], int(a[a.index('--shard-index') + 1]), int(a[a.index('--gpu') + 1])) for a in parsed}
    expected = {(('llada' if i < 4 else 'dream'), i % 4, 7 - i) for i in range(8)}
    assert len(parsed) == 8 and actual == expected
