"""Read-only inventory of the installed BFCL snapshot and this repository's exposure.

Run with the pinned BFCL Python, or pass --data-dir to any Python 3 interpreter.
No model imports, data preparation, scoring, or GPU work are performed.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
from importlib import metadata
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def digest(path):
    sha = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            sha.update(chunk)
    return sha.hexdigest()


def rows(path):
    """BFCL distributes JSONL under .json names as well as ordinary JSON."""
    text = path.read_text()
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    if isinstance(value, list):
        return value
    if isinstance(value, dict) and 'id' in value:
        return [value]
    raise ValueError(f'{path}: expected item records, not a category-to-ID mapping')


def build(data_dir, results_dir, additional_exposed=(), include_legacy_traces=False):
    prepared, exposed = {}, set()
    for name in ('items.jsonl', 'dev.jsonl', 'sanity.jsonl'):
        path = results_dir / name
        records = rows(path)
        ids = {r['id'] for r in records}
        exposed.update(ids)
        prepared[name] = dict(rows=len(records), unique_items=len(ids),
                              categories=dict(Counter(r['category'] for r in records)),
                              ids=sorted(ids), sha256=digest(path))
    # Optional provenance audit only. Fresh-study inventory never reads old outputs.
    runs = {}
    trace_paths = sorted((results_dir / 'traces').glob('*.jsonl')) if include_legacy_traces else []
    for path in trace_paths:
        n, run_ids, item_ids, orders, commits = 0, set(), set(), Counter(), set()
        for line in path.open():
            if not line.strip():
                continue
            r = json.loads(line)
            n += 1
            run_ids.add(r['run_id'])
            item_ids.add(r['item'])
            orders[r['order']] += 1
            if 'git_commit' in r.get('meta', {}):
                commits.add(r['meta']['git_commit'])
        exposed.update(item_ids)
        runs[path.name] = dict(rows=n, duplicate_run_ids=n - len(run_ids),
                               unique_items=len(item_ids), orders=dict(orders),
                               generation_commits=sorted(commits), sha256=digest(path))
    exposed.update(additional_exposed)
    categories = {}
    for path in sorted(data_dir.glob('BFCL_v4_*.json')):
        category = path.stem.removeprefix('BFCL_v4_')
        if category == 'format_sensitivity':
            selection = json.loads(path.read_text())
            ids = {i for group in selection.values() for i in group}
            kind = 'selection_manifest_not_new_questions'
            count = sum(len(group) for group in selection.values())
            extra = dict(selected_by_category={c: len(v) for c, v in selection.items()})
        else:
            records = rows(path)
            ids = {r['id'] for r in records}
            count, kind, extra = len(records), 'physical_question_records', {}
        answer = data_dir / 'possible_answer' / path.name
        categories[category] = dict(records=count, unique_ids=len(ids), kind=kind,
                                    exposed_ids=len(ids & exposed), unexposed_ids=len(ids - exposed),
                                    unexposed_item_ids=sorted(ids - exposed),
                                    answer_file=answer.exists(), sha256=digest(path),
                                    answer_sha256=digest(answer) if answer.exists() else None, **extra)
    return dict(audited_at=datetime.now(timezone.utc).isoformat(), data_dir=str(data_dir),
                results_dir=str(results_dir), exposure_definition='previously prepared IDs plus manual-inspection ledger; not model pretraining contamination',
                legacy_trace_audit_enabled=include_legacy_traces,
                additional_exposed_item_ids=sorted(set(additional_exposed)),
                exposed_unique_ids=len(exposed), exposed_item_ids=sorted(exposed),
                prepared=prepared, categories=categories, completed_traces=runs)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--data-dir', type=Path)
    ap.add_argument('--results-dir', type=Path, default=ROOT / 'results/bfcl')
    ap.add_argument('--output', type=Path)
    ap.add_argument('--exposure-ledger', type=Path,
                    default=ROOT / 'experiments/bfcl/final_stage/exposure.json')
    ap.add_argument('--include-legacy-traces', action='store_true',
                    help='optional provenance audit; not needed for the fresh-study inventory')
    a = ap.parse_args()
    try:
        dist = metadata.distribution('bfcl-eval')
    except metadata.PackageNotFoundError:
        dist = None
    if a.data_dir is None:
        if dist is None:
            ap.error('use the BFCL venv or supply --data-dir')
        a.data_dir = Path(dist.locate_file('bfcl_eval/data'))
    if not a.data_dir.is_dir():
        ap.error(f'missing data directory: {a.data_dir}')
    ledger = json.loads(a.exposure_ledger.read_text()) if a.exposure_ledger.exists() else {'items': []}
    result = build(a.data_dir, a.results_dir, [r['id'] for r in ledger['items']], a.include_legacy_traces)
    result['exposure_ledger'] = str(a.exposure_ledger) if a.exposure_ledger.exists() else None
    result['bfcl_eval_version'] = dist.version if dist else 'not installed in this interpreter; inspect snapshot metadata'
    text = json.dumps(result, indent=2) + '\n'
    if a.output:
        a.output.parent.mkdir(parents=True, exist_ok=True)
        a.output.write_text(text)
        print(f'wrote {a.output}; {len(result["categories"])} category files; {result["exposed_unique_ids"]} exposed IDs')
    else:
        print(text, end='')


if __name__ == '__main__':
    main()
