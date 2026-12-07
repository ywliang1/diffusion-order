"""Native, unchanged questions; conservative source-group exclusion before splitting."""
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from importlib import metadata
import json
import math
import random
import re
import unicodedata

from .common import CATEGORIES, FORMATS, MODELS, OUT, ROOT, SEED, canonical, rows, save, sha, snapshot, weights

RESERVE = 512
CONTEXT = 4096
QUOTAS = {'dev': (10, 10, 30), 'test': (50, 50, 100)}
AUXILIARY = ('multiple', 'parallel', 'parallel_multiple', 'live_parallel', 'live_parallel_multiple')


def data_dir():
    return metadata.distribution('bfcl-eval').locate_file('bfcl_eval/data')


def group_entries(entries):
    parent = {i: i for i in entries}
    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    seen = {}
    for i, (category, entry) in sorted(entries.items()):
        text = ' '.join(m['content'] for turn in entry['question'] for m in turn)
        text = re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', text).casefold()).strip()
        skeleton = re.sub(r'\d+(?:\.\d+)?', '<number>', text)
        skeleton = re.sub(r'"[^"\n]*"|\x27[^\x27\n]*\x27', '<value>', skeleton)
        docs = canonical(sorted(entry['function'], key=lambda f: f['name']))
        keys = [('request', text), ('request_template', skeleton), ('toolset', docs)]
        if category.startswith('live_'):
            keys.append(('live_function_document', category, i.rsplit('_', 1)[1].split('-')[1]))
        for key in keys:
            if key in seen:
                a, b = root(i), root(seen[key])
                if a != b: parent[max(a, b)] = min(a, b)
            else: seen[key] = i
    components = defaultdict(list)
    for i in entries: components[root(i)].append(i)
    groups = {i: 'source-' + __import__('hashlib').sha256(canonical(sorted(ids)).encode()).hexdigest()[:20]
              for ids in components.values() for i in ids}
    return groups


def prompt_messages(entry, hinted_functions, fmt):
    from bfcl_eval.model_handler.utils import formulate_system_prompt
    config = f'ret_fmt={fmt}&tool_call_tag=False&func_doc_fmt=json&prompt_fmt=plaintext&style=classic'
    messages = deepcopy(entry['question'][0])
    system = formulate_system_prompt(config, hinted_functions)
    if messages[0]['role'] == 'system': messages[0]['content'] = system + '\n\n' + messages[0]['content']
    else: messages.insert(0, dict(role='system', content=system))
    return messages


def catalog():
    from bfcl_eval.utils import load_dataset_entry
    data = data_dir()
    categories = CATEGORIES + AUXILIARY
    entries = {r['id']: (c, r) for c in categories for r in rows(data / f'BFCL_v4_{c}.json')}
    groups = group_entries(entries)
    # Only legacy prepared IDs are read, never prior predictions or scores.
    exposed, exclusion_hashes = set(), {}
    for name in ('items.jsonl', 'dev.jsonl', 'sanity.jsonl'):
        path = ROOT / 'results/bfcl' / name
        exposed.update(r['id'] for r in rows(path))
        exclusion_hashes[str(path.relative_to(ROOT))] = sha(path)
    ledger = ROOT / 'experiments/bfcl/final_stage/exposure.json'
    exposed.update(r['id'] for r in json.loads(ledger.read_text())['items'])
    exclusion_hashes[str(ledger.relative_to(ROOT))] = sha(ledger)
    bad = {groups[i] for i in exposed if i in groups}
    hinted = {c: {r['id']: r for r in load_dataset_entry(c)} for c in CATEGORIES}
    packets = []
    for i, (c, r) in sorted(entries.items()):
        if c not in CATEGORIES or groups[i] in bad: continue
        assert len(r['question']) == 1
        messages = {f: prompt_messages(r, hinted[c][i]['function'], f) for f in FORMATS}
        packets.append(dict(id=i, category=c, source_group=groups[i], native_entry=r,
            native_entry_sha256=__import__('hashlib').sha256(canonical(r).encode()).hexdigest(),
            eval_functions=r['function'], messages=messages,
            task='argument_filling' if len(r['function']) == 1 else 'function_selection_and_argument_filling'))
    save('catalog.jsonl', packets, True)
    counts = {c: dict(questions=sum(r['category'] == c for r in packets),
              groups=len({r['source_group'] for r in packets if r['category'] == c})) for c in CATEGORIES}
    files = {str(p.relative_to(data.parent)): sha(p) for c in categories
             for p in (data / f'BFCL_v4_{c}.json', data / 'possible_answer' / f'BFCL_v4_{c}.json') if p.exists()}
    # Pin the formatter and checker source actually installed in the isolated environment.
    code = {str(p.relative_to(data.parent)): sha(p) for p in sorted(data.parent.rglob('*.py'))}
    save('source_provenance.json', dict(bfcl_version=metadata.version('bfcl-eval'), data_sha256=files,
         package_python_sha256=code, exposure_input_sha256=exclusion_hashes,
         grouping='connected components of exact normalized requests, numeric/quoted-value request templates, exact toolsets, and category-local live function-document IDs',
         caveat='Conservative heuristic grouping does not guarantee detection of every semantic paraphrase.',
         clean_pool=counts, excluded_exposed_groups=len(bad)))
    print('Clean native pool after group exclusions:', counts)


def context():
    from transformers import AutoTokenizer
    data = rows(OUT / 'catalog.jsonl')
    profiles = {r['id']: dict(id=r['id'], counts={}, eligible=True) for r in data}
    for model in MODELS:
        tok = AutoTokenizer.from_pretrained(weights(model), trust_remote_code=True, use_fast=True)
        for r in data:
            lengths = {f: len(tok.apply_chat_template(r['messages'][f], tokenize=True, add_generation_prompt=True)) for f in FORMATS}
            profiles[r['id']]['counts'][model] = lengths
            profiles[r['id']]['eligible'] &= all(n + RESERVE <= CONTEXT for n in lengths.values())
    save('context_audit.json', dict(context_limit=CONTEXT, reserved_output_tokens=RESERVE,
         catalog_sha256=sha(OUT / 'catalog.jsonl'), profiles=list(profiles.values())))
    print('Context-compatible questions:', sum(p['eligible'] for p in profiles.values()), '/', len(profiles))


def split():
    packets = rows(OUT / 'catalog.jsonl')
    audit = json.loads((OUT / 'context_audit.json').read_text())
    assert audit['catalog_sha256'] == sha(OUT / 'catalog.jsonl')
    eligible = {r['id'] for r in audit['profiles'] if r['eligible']}
    used, splits = set(), {}
    rng = random.Random(SEED)
    # Reserve the whole component after selecting one representative question.
    for name in ('dev', 'test'):
        chosen = []
        for category, target in zip(CATEGORIES, QUOTAS[name]):
            groups = defaultdict(list)
            for r in packets:
                if r['category'] == category and r['id'] in eligible and r['source_group'] not in used:
                    groups[r['source_group']].append(r)
            keys = sorted(groups)
            rng.shuffle(keys)
            if len(keys) < target:
                raise RuntimeError(f'Insufficient clean groups for {name}/{category}: {len(keys)} < {target}; amend quotas before generation')
            for group in keys[:target]:
                pool = sorted(groups[group], key=lambda r: r['id'])
                r = deepcopy(rng.choice(pool))
                r['split'] = name
                chosen.append(r)
                used.add(group)
        splits[name] = sorted(chosen, key=lambda r: r['id'])
    assert len(used) == 250
    for name, selected in splits.items(): save(f'{name}.jsonl', selected, True)
    # Test answers are not used for prompt construction or budget calibration.
    wanted = {r['id'] for r in splits['dev']}
    answers = [r for c in CATEGORIES for r in rows(data_dir() / 'possible_answer' / f'BFCL_v4_{c}.json') if r['id'] in wanted]
    assert len(answers) == 50
    save('dev_answers.jsonl', sorted(answers, key=lambda r: r['id']), True)
    save('split_manifest.json', dict(seed=SEED, quotas=QUOTAS,
        selection='one uniformly chosen native question per selected source component; all component variants reserved from other splits',
        ids={name: [dict(id=r['id'], category=r['category'], source_group=r['source_group']) for r in selected]
             for name, selected in splits.items()},
        data_sha256={n: sha(OUT / n) for n in ('catalog.jsonl', 'context_audit.json', 'dev.jsonl', 'test.jsonl', 'dev_answers.jsonl', 'source_provenance.json')}))
    print('Native split fixed: 50 dev / 200 test questions; 250 disjoint source groups.')


def calibrate():
    from .score import score_text
    from .reference import render, annotation_defects
    data = rows(OUT / 'dev.jsonl')
    answers = {r['id']: r['ground_truth'] for r in rows(OUT / 'dev_answers.jsonl')}
    checks = []
    for r in data:
        texts = render(answers[r['id']], r['eval_functions'])
        defects = annotation_defects(answers[r['id']], r['eval_functions'])
        checked = {}
        for fmt, text in texts.items():
            result = score_text(r, answers[r['id']], text, fmt)
            checked[fmt] = result['correct']
            if not defects: assert result['correct'], (r['id'], fmt, result)
            else: assert not result['correct'], 'Review the annotation-defect detector'
        checks.append(dict(id=r['id'], gold_texts=texts, checker_valid=checked, annotation_defects=defects))
    save('dev_gold_checks.json', checks)
    good = sum(not r['annotation_defects'] for r in checks)
    print(f'{good}/50 native dev references pass both formats; {50-good} original answer-key defect(s) retained and flagged.')


def budget():
    from transformers import AutoTokenizer
    checks = json.loads((OUT / 'dev_gold_checks.json').read_text())
    lengths = {}
    for model in MODELS:
        tok = AutoTokenizer.from_pretrained(weights(model), trust_remote_code=True, use_fast=True)
        lengths[model] = {f: max(len(tok.encode(r['gold_texts'][f], add_special_tokens=False)) for r in checks) for f in FORMATS}
    longest = max(n for per_format in lengths.values() for n in per_format.values())
    length = 64 * math.ceil((longest + 1 + 32) / 64)
    if length > RESERVE: raise RuntimeError('Dev gold needs more than the reserved output budget; amend before model generation')
    save('dev_config.json', dict(stage='native-bfcl-development-only', seed=SEED,
        output_tokens=length, output_rule='round up (longest validated dev reference + EOS + 32-token margin) to a multiple of 64',
        dev_reference_max_tokens=lengths, context_limit=CONTEXT, masked_tokens_committed_per_pass=1,
        diffusion_passes=length, eos_rule='fill the entire canvas, then crop at the earliest final EOS by output position',
        main_generation_enabled=False))
    print('Dev output budget:', length, 'tokens; validated reference maxima:', lengths)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['catalog', 'context', 'split', 'calibrate', 'budget'])
    globals()[parser.parse_args().mode]()
