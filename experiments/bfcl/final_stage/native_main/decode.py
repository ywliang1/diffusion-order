"""Whole-response native decoding: no supplied function, argument spans or gold lengths."""
import ast
import random
import re

import torch

from dlm.models import slot_logits
from dlm.schedules import cf_pick

CALL_PREFIX = re.compile(r'^\s*(?:```(?:python)?\s*)?(?:\[\s*)?(?P<name>[A-Za-z_]\w*(?:\s*\.\s*[A-Za-z_]\w*)*)\s*\(')


def prefix_boundary(text):
    match = CALL_PREFIX.match(text)
    if not match: return None
    name = re.sub(r'\s+', '', match['name'])
    try:
        node = ast.parse(name, mode='eval').body
    except SyntaxError:
        return None
    if not isinstance(node, (ast.Name, ast.Attribute)): return None
    return dict(predicted_name=name, call_open_char_end=match.end(),
                argument_spill_characters=len(text) - match.end())


def crop(ids, end_ids):
    ends = set(end_ids)
    index = next((i for i, t in enumerate(ids) if t in ends), len(ids))
    return list(ids[:index]), index, index < len(ids)


@torch.inference_mode()
def diffusion(bundle, prompt_ids, length, policy, seed):
    if policy not in ('CF', 'L2R', 'NPF'): raise ValueError('Unknown native policy')
    if length < 1: raise ValueError('Empty output canvas')
    n = len(prompt_ids)
    x = torch.tensor([list(prompt_ids) + [bundle.mask_id] * length], device=bundle.device)
    remaining = list(range(length))
    tie_rng = random.Random(seed)
    phase = 'name_prefix' if policy == 'NPF' else policy
    transition, steps = None, []
    for step in range(length):
        logits = slot_logits(bundle.model, x, bundle.shifted)[0, [n + p for p in remaining]].float()
        logits[:, bundle.mask_id] = -float('inf')
        probabilities = torch.softmax(logits, dim=-1)
        confidence, token_ids = probabilities.max(dim=-1)  # First vocabulary index wins token ties.
        conf = dict(zip(remaining, confidence.tolist()))
        if phase in ('L2R', 'name_prefix'):
            pos, tied, margin = remaining[0], False, None
        else:
            pos, tied, margin = cf_pick(remaining, conf, tie_rng)
        local = remaining.index(pos)
        token = int(token_ids[local])
        assert int(x[0, n + pos]) == bundle.mask_id and token != bundle.mask_id
        x[0, n + pos] = token
        top = torch.topk(probabilities[local], min(5, probabilities.shape[-1]))
        steps.append(dict(step=step, position=pos, token_id=token, probability=conf[pos], phase=phase,
                          position_tie=tied, choice_margin=margin,
                          top_ids=top.indices.tolist(), top_probabilities=top.values.tolist()))
        remaining.remove(pos)
        if phase == 'name_prefix':
            assert pos == step, 'The prefix phase must be contiguous left-to-right'
            # Joint decoding matters: a BPE token may contain both '(' and argument characters.
            text = bundle.tok.decode(x[0, n:n + step + 1].tolist(), skip_special_tokens=False)
            boundary = prefix_boundary(text)
            if boundary is not None:
                transition = dict(**boundary, after_step=step, prefix_tokens=step + 1, generated_prefix=text)
                phase = 'CF'
    output_ids = x[0, n:].tolist()
    assert not remaining and len({s['position'] for s in steps}) == length
    assert x[0, :n].tolist() == list(prompt_ids), 'Prompt was changed'
    for s in steps: assert output_ids[s['position']] == s['token_id'], 'Committed token was rewritten'
    visible, eos_pos, eos_found = crop(output_ids, bundle.end_ids)
    eos_steps = [s['step'] for s in steps if s['token_id'] in bundle.end_ids]
    return dict(text=bundle.tok.decode(visible, skip_special_tokens=False),
        raw_text=bundle.tok.decode(output_ids, skip_special_tokens=False), output_ids=output_ids,
        steps=steps, forward_passes=length, eos_found=eos_found, eos_position=eos_pos,
        first_eos_commit_step=min(eos_steps) if eos_steps else None,
        prefix_transition=transition, prompt_tokens=n, output_canvas_tokens=length)
