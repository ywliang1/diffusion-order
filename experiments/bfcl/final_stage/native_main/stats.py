"""Paired, category-stratified source bootstrap and exact paired correctness test."""
import math

import numpy as np


def bootstrap_means(values, categories, replicates, seed):
    values = np.asarray(values, dtype=float)
    categories = np.asarray(categories)
    if values.ndim != 2 or len(values) != len(categories) or len(values) < 2:
        raise ValueError('Expected source-by-outcome values and category labels')
    if not np.isfinite(values).all() or replicates < 2:
        raise ValueError('Invalid observations or replicate count')
    groups = [np.flatnonzero(categories == s) for s in np.unique(categories)]
    rng = np.random.default_rng(seed)
    boot = np.empty((replicates, values.shape[1]))
    for start in range(0, replicates, 256):
        count = min(256, replicates-start)
        indices = np.concatenate([rng.choice(g, size=(count, len(g)), replace=True) for g in groups], axis=1)
        boot[start:start+count] = values[indices].mean(axis=1)
    return values.mean(axis=0), boot


def exact_paired_p(wins, losses):
    """Two-sided exact McNemar/binomial test on discordant paired questions."""
    if wins < 0 or losses < 0: raise ValueError('Negative discordance count')
    n = wins+losses
    if n == 0: return 1.0
    return min(1.0, 2*sum(math.comb(n, k) for k in range(min(wins, losses)+1))/2**n)


def estimate(center, bootstrap, primary=False, family_size=6):
    result = dict(estimate=float(center), ci95=np.quantile(bootstrap, [.025, .975]).tolist())
    if primary:
        tail = .05/(2*family_size)
        result['ci_bonferroni'] = np.quantile(bootstrap, [tail, 1-tail]).tolist()
        result['adjusted_coverage'] = 1-.05/family_size
    return result
