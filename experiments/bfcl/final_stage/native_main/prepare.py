"""Promote the previously reserved native questions without inspecting test answers."""
import argparse
import ast
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import subprocess

from .common import CATEGORIES, MODELS, OUT, REVISIONS, ROOT, SEED, SHARDS, rows, save, sha, snapshot

PARENT = OUT.with_name('native_v2')
PARENT_FREEZE = 'e19a095d3c2e86df09a2417869311da23424969b4df8ba292de5be48c070657c'
CONFIG = dict(stage='native-bfcl-held-out-main', seed=SEED, split='test',
    questions=200, category_counts=dict(zip(CATEGORIES, (50, 50, 100))),
    output_tokens=384, context_limit=4096, diffusion_passes=384,
    masked_tokens_committed_per_pass=1, main_generation_enabled=True,
    models=list(MODELS), shards=SHARDS, completions=2400,
    bootstrap_replicates=100000, bootstrap_seed=830291,
    primary_comparisons=['CF-L2R', 'NPF-CF', 'NPF-L2R'], primary_family_size=6,
    eos_rule='fill the entire canvas, then crop at the earliest final EOS by output position')
INPUTS = ('test.jsonl', 'split_manifest.json', 'source_provenance.json',
          'stop_token_audit.json', 'context_audit.json', 'native_question_audit.json')
ARTIFACTS = INPUTS + ('main_config.json', 'promotion_audit.json', 'software_validation.json')


def code_hashes():
    folder = Path(__file__).parent
    paths = list(folder.glob('*.py')) + [folder/'PREREG.md', folder/'run_main.sh']
    # Include every frozen parent dependency, including the unmodified scorer adapter.
    parent = json.loads((PARENT/'dev_freeze.json').read_text())
    paths += [ROOT/n for n in parent['code_sha256']]
    paths += [ROOT/'tests/test_bfcl_native_main.py']
    return {str(p.relative_to(ROOT)): sha(p) for p in sorted(set(paths))}


def prepare():
    from experiments.bfcl.final_stage.native_v2.run import verify as parent_verify
    parent_verify()
    if sha(PARENT/'dev_freeze.json') != PARENT_FREEZE:
        raise RuntimeError('Unexpected native development freeze')
    if (OUT/'freeze.json').exists():
        verify()
        print('Existing native main freeze verified; nothing regenerated')
        return
    if list((OUT/'traces').glob('*.jsonl')):
        raise RuntimeError('Refusing to prepare after held-out generation')
    OUT.mkdir(parents=True, exist_ok=True)
    for name in INPUTS:
        dest = OUT/name
        if dest.exists() and sha(dest) != sha(PARENT/name):
            raise RuntimeError(f'Changed promoted input: {name}')
        if not dest.exists(): shutil.copyfile(PARENT/name, dest)
    test, dev = rows(OUT/'test.jsonl'), rows(PARENT/'dev.jsonl')
    assert len(test) == len({r['id'] for r in test}) == len({r['source_group'] for r in test}) == 200
    assert Counter(r['category'] for r in test) == CONFIG['category_counts']
    assert not ({r['id'] for r in test} & {r['id'] for r in dev})
    assert not ({r['source_group'] for r in test} & {r['source_group'] for r in dev})
    assert all(r['split'] == 'test' and 'ground_truth' not in r for r in test)
    manifest = json.loads((OUT/'split_manifest.json').read_text())
    assert sha(OUT/'test.jsonl') == manifest['data_sha256']['test.jsonl']
    parent_config = json.loads((PARENT/'dev_config.json').read_text())
    assert CONFIG['output_tokens'] == parent_config['output_tokens'] == 384
    folder = Path(__file__).parent
    assert sha(folder/'decode.py') == sha(folder.parent/'native_v2/decode.py')
    def functions(path):
        return {n.name: ast.dump(n, include_attributes=False) for n in ast.parse(path.read_text()).body
                if isinstance(n, ast.FunctionDef)}
    a, b = functions(folder/'run.py'), functions(folder.parent/'native_v2/run.py')
    same = {name: a[name] == b[name] for name in ('ar_decode', 'load_bundle', 'preflight', 'atomic_state')}
    assert all(same.values())
    save('main_config.json', CONFIG)
    save('promotion_audit.json', dict(parent_freeze_sha256=PARENT_FREEZE,
        reserved_packet_sha256=sha(OUT/'test.jsonl'), packet_byte_identical_to_reservation=True,
        source_groups=200, dev_overlap=0, category_counts=CONFIG['category_counts'],
        decoder_byte_identical=True, runner_helpers_ast_identical=same,
        scoring='unchanged native_v2.score.score_text', test_answers_inspected_for_design=False))
    print('Promoted 200 previously reserved original questions; no test answers read')


def freeze():
    if (OUT/'freeze.json').exists():
        verify()
        print('Existing native main freeze verified')
        return
    prepare()
    from experiments.bfcl.final_stage.native_v2.run import validate_trace
    # Main cannot start from a partial development run.
    for model, expected in [('llada', 250), ('dream', 250), ('qwen', 100)]:
        assert len(validate_trace('dev', model, require_complete=True)) == expected
    summary = json.loads((PARENT/'dev_summary.json').read_text())
    assert sha(PARENT/'dev_scores.jsonl') == summary['scores_sha256']
    checks = json.loads((OUT/'software_validation.json').read_text())
    if not checks['all_passed'] or checks['code_sha256'] != code_hashes():
        raise RuntimeError('Main software checks are missing, failed or stale')
    for model in MODELS:
        assert snapshot(model) == REVISIONS[model]
    base = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    save('freeze.json', dict(scope='200 original native BFCL held-out single-turn questions',
        frozen_at_utc=datetime.now(timezone.utc).isoformat(), source_base_commit=base,
        parent_freeze_sha256=PARENT_FREEZE, development_scores_sha256=sha(PARENT/'dev_scores.jsonl'),
        no_native_main_predictions_before_freeze=True, code_sha256=code_hashes(),
        data_sha256={n: sha(OUT/n) for n in ARTIFACTS}, models=REVISIONS, config=CONFIG))
    print('Native main freeze:', sha(OUT/'freeze.json'))


def verify():
    frozen = json.loads((OUT/'freeze.json').read_text())
    if frozen['code_sha256'] != code_hashes():
        raise RuntimeError('Native main source changed after freeze; use a new version')
    for name, expected in frozen['data_sha256'].items():
        if sha(OUT/name) != expected: raise RuntimeError(f'Native main artifact changed: {name}')
    if frozen['config'] != CONFIG or not frozen['config']['main_generation_enabled']:
        raise RuntimeError('Native main configuration differs')
    for model in MODELS:
        if snapshot(model) != frozen['models'][model]: raise RuntimeError(f'Changed {model} snapshot')
    return frozen


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode', choices=['prepare', 'freeze', 'verify'])
    mode = p.parse_args().mode
    globals()[mode]()
