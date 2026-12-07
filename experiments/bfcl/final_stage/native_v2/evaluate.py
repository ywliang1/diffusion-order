"""Verify installed BFCL data/scorer provenance, then score the native dev pilot."""
from importlib import metadata
import json

from .common import CATEGORIES, OUT, sha, save
from .prepare import data_dir


def check_environment():
    from .run import verify
    verify()
    p = json.loads((OUT / 'source_provenance.json').read_text())
    if metadata.version('bfcl-eval') != p['bfcl_version']: raise RuntimeError('BFCL package version differs from the frozen native snapshot')
    package = data_dir().parent
    for name in ('utils.py', 'model_handler/utils.py', 'constants/default_prompts.py',
                 'constants/type_mappings.py', 'constants/model_config.py',
                 'eval_checker/ast_eval/ast_checker.py', 'model_handler/parser/json_parser.py'):
        if sha(package / name) != p['package_python_sha256'][name]: raise RuntimeError(f'BFCL scorer/formatter changed: {name}')
    for category in CATEGORIES:
        for name in (f'data/BFCL_v4_{category}.json', f'data/possible_answer/BFCL_v4_{category}.json'):
            if sha(package / name) != p['data_sha256'][name]: raise RuntimeError(f'BFCL data changed: {name}')


if __name__ == '__main__':
    from .score import main
    check_environment()
    main('dev')
    checks = json.loads((OUT / 'dev_gold_checks.json').read_text())
    save('dev_quality_notes.json', dict(all_native_questions_retained=True, original_answers_unmodified=True,
         annotation_defects={r['id']: r['annotation_defects'] for r in checks if r['annotation_defects']},
         json_scoring='strict complete JSON reader + unchanged official AST; official pipeline score also retained',
         interpretation='Official benchmark label defects are distinct from model mistakes; dev metrics are descriptive.'))
