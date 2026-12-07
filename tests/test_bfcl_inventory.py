import json

from experiments.bfcl.inventory import build, rows


def test_reads_bfcl_jsonl_and_json_arrays(tmp_path):
    path = tmp_path / 'data.json'
    path.write_text('{"id":"a"}\n{"id":"b"}\n')
    assert [r['id'] for r in rows(path)] == ['a', 'b']
    path.write_text('[{"id":"a"}, {"id":"b"}]')
    assert [r['id'] for r in rows(path)] == ['a', 'b']


def test_inventory_excludes_prepared_trace_and_manual_ids(tmp_path):
    data, results = tmp_path / 'data', tmp_path / 'results'
    data.mkdir()
    (results / 'traces').mkdir(parents=True)
    records = [{'id': f'simple_python_{i}'} for i in range(4)]
    (data / 'BFCL_v4_simple_python.json').write_text(json.dumps(records))
    # A format-selection manifest reuses question IDs, not independent examples.
    (data / 'BFCL_v4_format_sensitivity.json').write_text(json.dumps(
        {'simple_python': [r['id'] for r in records]}))
    prepared = [dict(id='simple_python_0', category='simple_python', schema=s)
                for s in ('original', 'reversed')]
    (results / 'items.jsonl').write_text(json.dumps(prepared))
    for name in ('dev.jsonl', 'sanity.jsonl'):
        (results / name).write_text('[]')
    trace = dict(run_id='r1', item='simple_python_1', order='CF')
    # Old traces are read only with an explicit provenance-audit option.
    (results / 'traces/test.jsonl').write_text('\n'.join(json.dumps(trace) for _ in range(2)))
    fresh = build(data, results, ['simple_python_2'])
    assert fresh['completed_traces'] == {}
    assert fresh['categories']['simple_python']['unexposed_item_ids'] == ['simple_python_1', 'simple_python_3']
    out = build(data, results, ['simple_python_2'], include_legacy_traces=True)
    assert out['prepared']['items.jsonl']['unique_items'] == 1
    assert out['completed_traces']['test.jsonl']['duplicate_run_ids'] == 1
    assert out['categories']['simple_python']['unexposed_item_ids'] == ['simple_python_3']
    assert out['categories']['format_sensitivity']['kind'] == 'selection_manifest_not_new_questions'
    assert out['categories']['format_sensitivity']['exposed_ids'] == 3
