"""Paired Monte-Carlo RMSE summaries from complete replication results."""
import argparse
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import t

METHODS = ('legacy', 'selected_flat', 'selected_per_claim',
           'selected_credibility', 'null', 'oracle')


def summarize_rmse(runs, bootstrap=2000, seed=1):
    """Use shared replication resamples, not policy-level resamples."""
    if bootstrap < 2 or runs.empty:
        raise ValueError('Require nonempty runs and at least two bootstrap draws')
    if runs[['n', 'seed', 'method']].isna().any().any():
        raise ValueError('Missing replication identifiers')
    medians, pairs = [], []
    for n, group in runs.groupby('n', sort=True):
        if set(group.method) != set(METHODS):
            raise ValueError('Unexpected or missing model variant')
        wide = group.pivot(index='seed', columns='method', values='relative_rmse')
        values = wide.loc[:, list(METHODS)].sort_index().to_numpy(dtype=float)
        if not np.isfinite(values).all() or (values < 0).any():
            raise ValueError('Require complete finite nonnegative paired RMSE values')
        count = len(values)
        indices = np.random.default_rng(seed).integers(count, size=(bootstrap, count))

        def median_mcse(x):
            if count < 2:
                return np.nan
            return float(np.median(x[indices], axis=1).std(ddof=1))

        for i, method in enumerate(METHODS):
            x = values[:, i]
            medians.append(dict(n=n, method=method, repetitions=count,
                                median_rmse=np.median(x), median_mcse=median_mcse(x)))
        for j, i in combinations(range(len(METHODS)), 2):
            delta = values[:, i] - values[:, j]
            mean = delta.mean()
            half = (t.ppf(.975, count-1)*delta.std(ddof=1)/np.sqrt(count)
                    if count > 1 else np.nan)
            better = int((delta < 0).sum())
            ties = int((delta == 0).sum())
            pairs.append(dict(n=n, first=METHODS[i], second=METHODS[j], repetitions=count,
                              mean_delta=mean, lower95=mean-half, upper95=mean+half,
                              median_delta=np.median(delta), median_delta_mcse=median_mcse(delta),
                              better=better, ties=ties, worse=count-better-ties,
                              share_better=better/count))
    return pd.DataFrame(medians), pd.DataFrame(pairs)


def write_rmse_summaries(runs, output):
    medians, pairs = summarize_rmse(runs)
    medians.to_csv(Path(output)/'rmse_medians.csv', index=False)
    pairs.to_csv(Path(output)/'rmse_pairs.csv', index=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runs', nargs='+', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() and (not args.output.is_dir() or any(args.output.iterdir())):
        parser.error('Choose an empty output directory')
    runs = pd.concat([pd.read_csv(path, keep_default_na=False) for path in args.runs], ignore_index=True)
    args.output.mkdir(parents=True, exist_ok=True)
    write_rmse_summaries(runs, args.output)


if __name__ == '__main__':
    main()
