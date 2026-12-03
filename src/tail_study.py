"""Exploratory tail comparison with fixed GLM specifications."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import genpareto

from .load import load_joined
from .models import FREQUENCY, SEVERITY, fit_component, tariff_table, premium_components
from .prepare import prepare
from .synthetic import synthetic_data, oracle

REFERENCE_SEED = 1900
REFERENCE_SIZE = 500_000
CREDIBILITY_COUNTS = (500, 2000, 10000)


def excess_mean(amounts, cap):
    amounts = np.asarray(amounts, dtype=float)
    if not len(amounts) or not np.isfinite(amounts).all() or (amounts <= 0).any():
        raise ValueError('Require positive finite individual claims')
    if not np.isfinite(cap) or cap <= 0:
        raise ValueError('Require positive finite cap')
    return float(np.maximum(amounts - cap, 0).mean())


def credibility(local, reference, n_claims, k):
    if not np.isfinite([local, reference, n_claims, k]).all() or n_claims <= 0 or k < 0 or min(local, reference) < 0:
        raise ValueError('Invalid credibility inputs')
    return (n_claims * local + k * reference) / (n_claims + k)


def threshold_diagnostics(amounts, quantiles=(.99, .995, .999), min_excess=100):
    """GPD sensitivity only; 100 exceedances is a heuristic, not a fit guarantee."""
    amounts = np.asarray(amounts, dtype=float)
    rows = []
    for q in quantiles:
        cap = float(np.quantile(amounts, q))
        excess = amounts[amounts > cap] - cap
        row = {'quantile': q, 'cap': cap, 'exceedances': len(excess),
               'mean_excess_conditional': float(excess.mean()) if len(excess) else np.nan,
               'empirical_excess_per_claim': excess_mean(amounts, cap),
               'gpd_shape': np.nan, 'gpd_scale': np.nan, 'gpd_excess_per_claim': np.nan,
               'gpd_status': 'too few exceedances'}
        if len(excess) >= min_excess:
            try:
                shape, _, scale = genpareto.fit(excess, floc=0)
                row.update(gpd_shape=shape, gpd_scale=scale)
                if np.isfinite(shape) and np.isfinite(scale) and shape < 1 and scale > 0:
                    row.update(gpd_excess_per_claim=len(excess)/len(amounts)*scale/(1-shape),
                               gpd_status='diagnostic only')
                else:
                    row['gpd_status'] = 'no finite fitted mean'
            except (ValueError, RuntimeError, FloatingPointError) as exc:
                row['gpd_status'] = type(exc).__name__
        rows.append(row)
    return pd.DataFrame(rows)


def compare(n, seed, reference_claims, *, split_seed=None):
    raw, claims = synthetic_data(n, seed)
    joined, claims, _ = load_joined(raw, claims)
    train, test, decisions = prepare(joined, claims, seed=seed+1_000_000 if split_seed is None else split_seed)
    cap = decisions['severity_cap_eur']
    amounts = claims.loc[claims.IDpol.isin(train.IDpol), 'ClaimAmount'].to_numpy()
    fm = fit_component(train, decisions['references'], FREQUENCY, 'frequency')
    sm = fit_component(train, decisions['references'], SEVERITY, 'severity')
    _, meta = tariff_table(fm, sm, train, decisions)
    local = excess_mean(amounts, cap)
    reference = excess_mean(reference_claims, cap)
    freq = np.asarray(fm.predict(test))
    mean = np.asarray(sm.predict(test))
    body, per_claim = premium_components(freq, mean, meta['calibration_body'], local)
    true_total, true_tail = oracle(test, cap)
    exposure = test.Exposure.to_numpy()
    tails = {'flat': np.full(len(test), meta['tail_surcharge_eur']), 'per_claim': per_claim}
    for k in CREDIBILITY_COUNTS:
        tails[f'credibility_{k}'] = premium_components(freq, mean, meta['calibration_body'], credibility(local, reference, len(amounts), k))[1]
    for multiplier in (.5, 1.5):
        tails[f'credibility_2000_ref_{multiplier}'] = premium_components(freq, mean, meta['calibration_body'], credibility(local, multiplier*reference, len(amounts), 2000))[1]
    rows = []
    for method, tail in tails.items():
        premium = body + tail
        rows.append({'n': n, 'seed': seed, 'method': method, 'train_claims': len(amounts),
                     'cap': cap, 'exceedances': int((amounts > cap).sum()),
                     'extreme_count_3cap': int((amounts > 3*cap).sum()),
                     'tail_per_year': np.average(tail, weights=exposure),
                     'oracle_tail_per_year': np.average(true_tail, weights=exposure),
                     'tail_rmse': np.sqrt(np.average((tail-true_tail)**2, weights=exposure)),
                     'premium_relative_rmse': np.sqrt(np.average((premium/true_total-1)**2, weights=exposure)),
                     'test_ae': test.ClaimAmount.sum()/np.dot(exposure, premium)})
    return rows, threshold_diagnostics(amounts)


def run(output, repetitions=60, sizes=(6500, 25000, 100000)):
    output = Path(output)
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError('Choose an empty output directory')
    if not 1 <= repetitions <= 1000 or not sizes or any(n < 2000 for n in sizes):
        raise ValueError('Invalid experiment size')
    _, reference = synthetic_data(REFERENCE_SIZE, REFERENCE_SEED)
    reference = reference.ClaimAmount.to_numpy()
    baseline, diagnostics = compare(6500, 123, reference, split_seed=123)
    rows, sensitivity = [], []
    for n in sizes:
        for i in range(repetitions):
            seed = n * 10 + i
            result, thresholds = compare(n, seed, reference)
            rows.extend(result)
            thresholds.insert(0, 'seed', seed)
            thresholds.insert(0, 'n', n)
            sensitivity.append(thresholds)
    results = pd.DataFrame(rows)
    summary = results.groupby(['n', 'method']).agg(
        repetitions=('seed', 'size'), median_tail=('tail_per_year', 'median'),
        tail_p05=('tail_per_year', lambda x: x.quantile(.05)),
        tail_p95=('tail_per_year', lambda x: x.quantile(.95)),
        median_oracle_tail=('oracle_tail_per_year', 'median'),
        mean_tail_rmse=('tail_rmse', 'mean'),
        median_relative_rmse=('premium_relative_rmse', 'median')).reset_index()
    output.mkdir(parents=True, exist_ok=True)
    for name, table in [('runs', results), ('summary', summary), ('thresholds', pd.concat(sensitivity)),
                        ('historical_seed', pd.DataFrame(baseline)), ('historical_thresholds', diagnostics)]:
        table.to_csv(output / f'{name}.csv', index=False)
    print(summary.to_string(index=False))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', default='results/tail')
    parser.add_argument('--repetitions', type=int, default=60)
    parser.add_argument('--sizes', nargs='+', type=int, default=[6500, 25000, 100000])
    args = parser.parse_args()
    run(args.output, args.repetitions, args.sizes)


if __name__ == '__main__':
    main()
