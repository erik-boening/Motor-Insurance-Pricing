import numpy as np
import pandas as pd
import pytest

from src.confirmation import concentration, replicate, summarize


def test_concentration_ties_and_order():
    e = np.array([1., 2., 1.])
    loss = np.array([0., 2., 4.])
    assert concentration(e, loss, np.ones(3)) == pytest.approx(0.)
    p = np.array([1., 1., 2.])
    assert concentration(e, loss, p) == pytest.approx(concentration(e[::-1], loss[::-1], p[::-1]))
    assert np.isnan(concentration(e, np.zeros(3), p))


def test_confirmation_smoke():
    rows, recovery, draws = replicate(6500, 0, np.array([1000., 500000.]), bootstrap=2)
    assert len(rows) == 6 and len(recovery) == 6 and len(draws) == 12
    assert all(np.isfinite(r['relative_rmse']) for r in rows)
    assert next(r for r in rows if r['method'] == 'oracle')['relative_rmse'] == 0
    summary = summarize(pd.DataFrame(rows))
    assert summary.loc[summary.method == 'legacy', 'mean_rmse_delta'].iloc[0] == 0
