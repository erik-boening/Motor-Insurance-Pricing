import numpy as np
import pandas as pd
import pytest
from scipy.integrate import quad
from scipy.stats import gamma

from src.tail_study import credibility, excess_mean, oracle, threshold_diagnostics, compare


def test_oracle_excess_against_integration():
    frame = pd.DataFrame({'DrivAge': [20, 40], 'BonusMalus': [100, 100], 'Density': [100, 100]})
    cap = 13534.55
    total, tail = oracle(frame, cap)
    for i, (rate, theta) in enumerate(((.14*1.9, 2070), (.14, 1800))):
        expected = sum(p*s*quad(lambda y: gamma.sf(y, a=2), cap/s, np.inf)[0]
                       for p, s in ((.998, theta), (.002, 70*theta)))
        assert tail[i] == pytest.approx(rate*expected, rel=1e-8)
        assert total[i] == pytest.approx(rate*2*theta*1.138)


def test_excess_and_credibility():
    assert excess_mean([1, 4, 10], 4) == 2
    assert credibility(2, 6, 10, 0) == 2
    assert credibility(2, 6, 10, 10) == 4
    with pytest.raises(ValueError):
        credibility(2, np.nan, 10, 10)
    diagnostics = threshold_diagnostics(np.arange(1, 1001))
    assert diagnostics.gpd_status.eq('too few exceedances').all()


def test_historical_tail_study():
    rows, diagnostics = compare(6500, 123, np.array([1000., 500000.]), split_seed=123)
    flat = rows[0]
    assert flat['train_claims'] == 776
    assert flat['tail_per_year'] == pytest.approx(144.24, abs=.01)
    assert flat['oracle_tail_per_year'] == pytest.approx(113.88, abs=.02)
    assert len(rows) == 7
    assert diagnostics.exceedances.tolist() == [8, 4, 1]
    assert all(np.isfinite(row['premium_relative_rmse']) for row in rows)
