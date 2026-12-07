"""Paired source-cluster bootstrap; all outcomes share the same resamples."""
import numpy as np


def bootstrap_means(values, strata, replicates, seed):
    values = np.asarray(values, dtype=float)
    strata = np.asarray(strata)
    if values.ndim != 2 or values.shape[0] != len(strata) or len(strata) < 2:
        raise ValueError('Expected a source-by-outcome matrix and matching source strata')
    if not np.isfinite(values).all() or replicates < 2:
        raise ValueError('Nonfinite observations or insufficient bootstrap replicates')
    groups = [np.flatnonzero(strata == s) for s in np.unique(strata)]
    rng = np.random.default_rng(seed)
    boot = np.empty((replicates, values.shape[1]))
    for start in range(0, replicates, 256):
        count = min(256, replicates - start)
        indices = np.concatenate([rng.choice(g, size=(count, len(g)), replace=True) for g in groups], axis=1)
        boot[start:start + count] = values[indices].mean(axis=1)
    return values.mean(axis=0), boot


def interval(estimate, bootstrap, primary=False):
    result = dict(estimate=float(estimate), ci95=[float(x) for x in np.quantile(bootstrap, [.025, .975])])
    if primary:
        result['ci97_5_bonferroni'] = [float(x) for x in np.quantile(bootstrap, [.0125, .9875])]
        result['positive_adjusted_interval'] = result['ci97_5_bonferroni'][0] > 0
    return result
