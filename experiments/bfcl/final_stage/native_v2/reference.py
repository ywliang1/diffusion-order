"""Render one checker-valid reference for dev coverage; never used for generation."""
import json


def materialize(value, schema):
    if isinstance(value, dict):
        properties = schema.get('properties', {})
        required = set(schema.get('required', []))
        result = {}
        for key, options in value.items():
            assert isinstance(options, list)
            child = properties.get(key, schema.get('additionalProperties', {}))
            if not isinstance(child, dict): child = {}
            if not options:
                # Some native labels encode a required empty array as [] instead of [[]].
                # Render the intended empty container for dev length coverage, but flag
                # the unsatisfiable official label separately; never rewrite ground truth.
                if child.get('type') in ('array', 'tuple'): result[key] = []
                else: raise ValueError(f'No reference alternatives for {key}')
                continue
            if options[0] == '' and key not in required: continue
            result[key] = materialize(options[0], child)
        return result
    if isinstance(value, list):
        child = schema.get('items', {})
        return [materialize(v, child) for v in value]
    return value


def annotation_defects(ground_truth, functions):
    docs = {f['name']: f for f in functions}
    result = []
    for call in ground_truth:
        for name, parameters in call.items():
            required = docs[name]['parameters']['required']
            for key, options in parameters.items():
                if not options:
                    result.append(dict(function=name, parameter=key, required=key in required,
                        defect='empty set of accepted values in the original answer key'))
    return result


def render(ground_truth, functions):
    docs = {f['name']: f for f in functions}
    python_calls, json_calls = [], []
    for call in ground_truth:
        (name, parameters), = call.items()
        values = materialize(parameters, docs[name]['parameters'])
        python_calls.append(name + '(' + ', '.join(f'{k}={v!r}' for k, v in values.items()) + ')')
        json_calls.append(dict(function=name, parameters=values))
    return dict(python='[' + ', '.join(python_calls) + ']', json=json.dumps(json_calls))
