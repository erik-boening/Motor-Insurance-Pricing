import numpy as np
import pandas as pd
import pytest

from src.load import load_joined
from src.models import predict_premium, tariff_table
from src.prepare import prepare
from src.selection import CANDIDATES, candidate_name, select_models
from src.synthetic import synthetic_data


def test_selection_uses_pooled_fold_scores_and_ignores_test_claims():
    raw, claims = synthetic_data(6500, 123)
    joined, claims, _ = load_joined(raw, claims)
    train, test, decisions = prepare(joined, claims, seed=123)
    freq, sev, ranking, folds = select_models(train, claims)
    for component, model in [('frequency', freq), ('severity', sev)]:
        candidates = ranking.loc[ranking.component == component]
        assert set(candidates.candidate) == {candidate_name(c) for c in CANDIDATES}
        chosen = candidates.loc[candidates.selected]
        assert len(chosen) == 1
        assert chosen.cv_deviance.iloc[0] == candidates.cv_deviance.min()
        assert chosen.parameters.iloc[0] == len(model.params)
        for row in candidates.dropna(subset=['cv_deviance']).itertuples():
            group = folds.loc[(folds.component == component) & (folds.candidate == row.candidate)]
            assert len(group) == 5 and group.error.eq('').all()
            assert row.cv_deviance == pytest.approx(np.average(group.deviance, weights=group.weight))
            assert group.weight.sum() == (len(train) if component == 'frequency' else train.ClaimNb.sum())
    tariff, meta = tariff_table(freq, sev, train, decisions)
    assert np.dot(train.Exposure, predict_premium(freq, sev, train, meta)) == pytest.approx(train.ClaimAmount.sum())
    changed = claims.copy()
    changed.loc[changed.IDpol.isin(test.IDpol), 'ClaimAmount'] *= 25
    changed = pd.concat([changed, pd.DataFrame({'IDpol': [test.IDpol.iloc[0]]*5, 'ClaimAmount': [100.]*5})])
    freq2, sev2, rank2, folds2 = select_models(train, changed)
    pd.testing.assert_frame_equal(ranking, rank2)
    pd.testing.assert_frame_equal(folds, folds2)
    pd.testing.assert_series_equal(freq.params, freq2.params)
    pd.testing.assert_series_equal(sev.params, sev2.params)
    freq3, sev3, rank3, folds3 = select_models(train.sample(frac=1, random_state=77), claims)
    pd.testing.assert_frame_equal(ranking, rank3)
    pd.testing.assert_frame_equal(folds, folds3)
    pd.testing.assert_series_equal(freq.params, freq3.params)
    pd.testing.assert_series_equal(sev.params, sev3.params)


def test_candidate_set_includes_baselines_and_separate_density_effect():
    assert len(CANDIDATES) == len(set(CANDIDATES))
    assert () in CANDIDATES
    assert ('DrivAgeBand', 'BonusMalusStep') in CANDIDATES
    assert ('DrivAgeBand', 'BonusMalusStep', 'logDensityCentered') in CANDIDATES
    assert ('logDensityCentered',) in CANDIDATES
    assert ('DrivAgeBand', 'BonusMalusStep', 'VehBrandGroup') in CANDIDATES


def test_rank_deficient_severity_candidates_are_not_selected():
    raw, claims = synthetic_data(2000, 77)
    young_ids = raw.loc[raw.DrivAge < 26, 'IDpol']
    claims = claims.loc[~claims.IDpol.isin(young_ids)]
    joined, claims, _ = load_joined(raw, claims)
    train, _, _ = prepare(joined, claims, seed=77)
    _, _, ranking, _ = select_models(train, claims, seed=77, n_folds=3)
    severity = ranking.loc[ranking.component == 'severity']
    age = severity.loc[severity.candidate == 'DrivAgeBand'].iloc[0]
    assert pd.isna(age.cv_deviance)
    assert 'rank deficient' in age.error
    assert not age.selected
    assert severity.selected.sum() == 1
