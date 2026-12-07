"""Queue fixed native main shards onto any number of available GPUs."""
import argparse
from datetime import datetime, timezone
import os
import json
import subprocess
import sys
import time

from .common import MODELS, OUT, ROOT, SHARDS
from .run import read_shard, verify, stem


def launch(gpus, check=False):
    verify()
    jobs = []
    for model in MODELS:
        for shard in range(SHARDS[model]):
            found, expected = read_shard('test', model, shard)
            state_path = OUT / 'traces' / f'{stem("test", model, shard)}.state.json'
            state = json.loads(state_path.read_text()) if state_path.exists() else {}
            if len(found) < len(expected) or state.get('status') != 'complete':
                jobs.append((model, shard, len(found), len(expected)))
    if not jobs:
        print('All native main generations already complete. Run native_main.evaluate in the BFCL environment.')
        return
    if check:
        for i, gpu in enumerate(gpus):
            model, shard, _, _ = jobs[i % len(jobs)]
            subprocess.run([sys.executable, '-u', '-m', 'experiments.bfcl.final_stage.native_main.run', 'run',
                '--model', model, '--shard', str(shard), '--gpu', str(gpu), '--check'], check=True, cwd=ROOT)
        print('Native worker preflight passed; no weights loaded or predictions generated.')
        return
    (OUT / 'logs').mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + f'-{os.getpid()}'
    available, active, failed = list(gpus), [], []
    try:
        while jobs or active:
            while jobs and available:
                model, shard, saved, total = jobs.pop(0)
                gpu = available.pop(0)
                path = OUT / 'logs' / f'test-{model}-shard{shard}-{stamp}.log'
                stream = path.open('w')
                argv = [sys.executable, '-u', '-m', 'experiments.bfcl.final_stage.native_main.run', 'run',
                        '--model', model, '--shard', str(shard), '--gpu', str(gpu)]
                process = subprocess.Popen(argv, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT)
                active.append((process, gpu, model, shard, stream, path))
                print(f'START {model}/{shard} on cuda:{gpu}: {saved}/{total} saved; log {path}', flush=True)
            unfinished = []
            for process, gpu, model, shard, stream, path in active:
                code = process.poll()
                if code is None:
                    unfinished.append((process, gpu, model, shard, stream, path))
                    continue
                stream.close()
                available.append(gpu)
                print('COMPLETE' if code == 0 else 'FAILED', f'{model}/{shard}', f'exit={code}', path, flush=True)
                if code: failed.append((model, shard))
            active = unfinished
            if active: time.sleep(1)
    except BaseException:
        for process, *_ in active: process.terminate()
        for process, _, _, _, stream, _ in active:
            process.wait()
            stream.close()
        raise
    if failed: raise SystemExit(f'Native main workers failed: {failed}; inspect logs and rerun to resume')
    print('Native held-out generation complete. Run native_main.evaluate in the BFCL environment.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gpus', default='0,1,2,3,4,5,6,7')
    parser.add_argument('--check', action='store_true')
    a = parser.parse_args()
    gpus = [int(s) for s in a.gpus.split(',')]
    if not gpus or min(gpus) < 0 or len(set(gpus)) != len(gpus): parser.error('GPU indices must be distinct nonnegative integers')
    launch(gpus, a.check)
