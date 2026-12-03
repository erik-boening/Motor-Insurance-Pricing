import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm

from src.age_selection import CUTS, candidates, choose, replicate, select
from src.load import load_joined
from src.models import fit_glm, premium_components
from src.prepare import prepare, fold_preprocessing, validate_tariff_inputs
from src.synthetic import synthetic_data


def test_candidate_grid_and_paired_one_se():
    for component in ('frequency', 'severity'):
        grid = candidates(component)
        assert len(grid) == len(set(grid)) == 28
        assert {cut for _, cut in grid if cut is not None} == set(CUTS)
    scores = {'complex': np.ones(5), 'simple': np.array([.9, 1.1, 1.1, .9, 1.05])}
    parameters = {'simple': 1, 'complex': 4}
    assert choose(scores, np.ones(5), parameters, False) == 'complex'
    assert choose(scores, np.ones(5), parameters, True) == 'simple'
    scores['simple'] = np.full(5, 1.1)
    assert choose(scores, np.ones(5), parameters, True) == 'complex'


def test_original_reference_and_merged_candidate():
    results = pd.DataFrame(replicate(6500, 123, split_seed=123)).set_index('method')
    assert results.loc['fixed', 'relative_rmse'] == pytest.approx(.148009350372443, rel=1e-8)
    assert results.loc['legacy', 'ae'] == pytest.approx(.7552744, abs=1e-6)
    assert results.loc['cv_merged', 'frequency_cut'] == 25
    assert results.loc['cv_merged', 'severity_cut'] == 30
    assert results.loc['cv_merged', 'parameters'] == 6


def test_selection_invariant_to_test_claims_and_input_order():
    raw, claims = synthetic_data(6500, 123)
    joined, claims, _ = load_joined(raw, claims)
    train, test, _ = prepare(joined, claims, seed=123)
    first, rejected = select(train, claims, 123)
    changed = claims.copy()
    changed.loc[changed.IDpol.isin(test.IDpol), 'ClaimAmount'] *= 25
    changed = pd.concat([changed, pd.DataFrame({'IDpol': [test.IDpol.iloc[0]]*5,
                                               'ClaimAmount': [100.]*5})], ignore_index=True)
    second, rejected2 = select(train.sample(frac=1, random_state=77), changed, 123)
    assert rejected == rejected2
    for name in first:
        for (c1, m1), (c2, m2) in zip(first[name], second[name], strict=True):
            assert c1 == c2
            np.testing.assert_array_equal(m1.params, m2.params)


def test_poisson_separation_and_finite_fit():
    x = np.array([[1., 0.], [1., 0.], [1., 1.], [1., 1.]])
    with pytest.raises(ValueError, match='Poisson separation'):
        fit_glm(sm.GLM([1, 2, 0, 0], x, family=sm.families.Poisson()))
    fit = fit_glm(sm.GLM([1, 2, 1, 0], x, family=sm.families.Poisson()))
    assert fit.converged
    # Positive rows alone have rank one; zero rows on both sides prevent separation.
    x2 = np.array([[1., 0.], [1., -1.], [1., 1.]])
    assert fit_glm(sm.GLM([1, 0, 0], x2, family=sm.families.Poisson())).converged


@pytest.mark.parametrize('column,value', [('DrivAge', 150), ('DrivAge', 20.5),
    ('BonusMalus', 10), ('BonusMalus', 1000), ('Density', 1e9), ('Exposure', 0)])
def test_tariff_domain(column, value):
    frame = pd.DataFrame({'DrivAge': [35.], 'BonusMalus': [100.], 'Density': [100.], 'Exposure': [1.]})
    frame[column] = value
    with pytest.raises(ValueError):
        validate_tariff_inputs(frame)


def test_missing_training_age_band_is_not_reference():
    raw, claims = synthetic_data(6500, 123)
    joined, _, _ = load_joined(raw, claims)
    young = joined.DrivAge <= 20
    with pytest.raises(ValueError, match='Age band absent'):
        fold_preprocessing(joined.loc[~young], joined.loc[young])


def test_shared_premium_components():
    body, tail = premium_components(np.array([.1, .2]), np.array([3000., 4000.]), 1.1, 500.)
    np.testing.assert_allclose(body, [330., 880.])
    np.testing.assert_allclose(tail, [50., 100.])
