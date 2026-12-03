import numpy as np
import pandas as pd
import pytest
from scipy.stats import t

from src.study_summary import METHODS, summarize_rmse


def example():
    values = {'legacy': [2., 4., 6.], 'selected_flat': [1., 4., 9.]}
    return pd.DataFrame([{'n': 6500, 'seed': seed, 'method': method,
                          'relative_rmse': values.get(method, [1., 2., 3.])[seed]}
                         for method in METHODS for seed in range(3)])


def test_paired_statistics_and_order():
    runs = example()
    medians, pairs = summarize_rmse(runs, bootstrap=100)
    assert len(medians) == 6 and len(pairs) == 15
    row = pairs.loc[(pairs['first'] == 'selected_flat') & (pairs['second'] == 'legacy')].iloc[0]
    delta = np.array([-1., 0., 3.])
    half = t.ppf(.975, 2)*delta.std(ddof=1)/np.sqrt(3)
    assert row.mean_delta == pytest.approx(delta.mean())
    assert row.lower95 == pytest.approx(delta.mean()-half)
    assert row.upper95 == pytest.approx(delta.mean()+half)
    assert row.median_delta == 0
    assert (row.better, row.ties, row.worse) == (1, 1, 1)
    assert row.share_better == pytest.approx(1/3)
    shuffled = summarize_rmse(runs.sample(frac=1, random_state=10), bootstrap=100)
    pd.testing.assert_frame_equal(medians, shuffled[0])
    pd.testing.assert_frame_equal(pairs, shuffled[1])


@pytest.mark.parametrize('bad', ['missing', 'duplicate', 'nonfinite'])
def test_reject_incomplete_pairs(bad):
    runs = example()
    if bad == 'missing':
        runs = runs.iloc[1:]
    elif bad == 'duplicate':
        runs = pd.concat([runs, runs.iloc[:1]])
    else:
        runs.loc[0, 'relative_rmse'] = np.inf
    with pytest.raises(ValueError):
        summarize_rmse(runs)


def test_single_replication_has_no_mc_uncertainty_estimate():
    medians, pairs = summarize_rmse(example().query('seed == 0'))
    assert medians.median_mcse.isna().all()
    assert pairs[['lower95', 'upper95', 'median_delta_mcse']].isna().all().all()
