import numpy as np
import pandas as pd
import pytest
from src.synthetic import synthetic_data
from src.load import load_joined
from src.prepare import prepare, fold_preprocessing, add_fold_claim_targets
from src.models import model_frequency, model_severity, tariff_table
from src.nested_validation import inner_cv


def test_holdout_outcomes_do_not_change_training():
    freq, claims = synthetic_data(6500, 123)

    def fit(f, s):
        joined, linked, _ = load_joined(f, s)
        train, test, decisions = prepare(joined, linked, seed=123)
        fm, _ = model_frequency(train, decisions['references'])
        sm, _ = model_severity(train, decisions['references'], 2)
        tariff, meta = tariff_table(fm, sm, train, decisions)
        folds, rank = inner_cv(train, linked, seed=123, quantiles=(.995, .999), severity_steps=(2, 3))
        return train, test, decisions, tariff, meta, folds, rank

    original = fit(freq, claims)
    test_ids = original[1].IDpol
    policy = test_ids.iloc[0]
    freq.loc[freq.IDpol.isin(test_ids), 'Region'] = 'Unknown'
    freq.loc[freq.IDpol == policy, 'ClaimNb'] += 5
    claims.loc[claims.IDpol.isin(test_ids), 'ClaimAmount'] *= 25
    claims = pd.concat([claims, pd.DataFrame({'IDpol': [policy]*5, 'ClaimAmount': [100.]*5})], ignore_index=True)
    changed = fit(freq, claims)
    pd.testing.assert_frame_equal(original[0], changed[0])
    assert original[1].IDpol.equals(changed[1].IDpol)
    assert changed[1].loc[changed[1].IDpol == policy, 'ClaimNb'].iloc[0] > 4
    assert original[2] == changed[2]
    pd.testing.assert_frame_equal(original[3], changed[3])
    assert original[4] == changed[4]
    for i in (5, 6):
        pd.testing.assert_frame_equal(original[i], changed[i])


def test_rare_and_unseen_categories():
    f, s = synthetic_data(6500, 123)
    joined, _, _ = load_joined(f, s)
    fit, valid = joined.iloc[:5200].copy(), joined.iloc[5200:].copy()
    fit.loc[fit.index[0], 'Region'] = 'Rare'
    valid.loc[valid.index[0], 'Region'] = 'New'
    train, test, refs, maps = fold_preprocessing(fit, valid)
    assert 'Rare' not in maps['RegionGroup']
    assert train.RegionGroup.iloc[0] == test.RegionGroup.iloc[0] == 'Sonstige'
    assert len(maps['RegionGroup']) == 3
    assert train.RegionGroup.cat.categories.equals(test.RegionGroup.cat.categories)
    fit.loc[fit.index[0], 'Region'] = 'R1'
    _, test, refs, _ = fold_preprocessing(fit, valid)
    assert test.RegionGroup.iloc[0] == refs['RegionGroup']


@pytest.mark.parametrize('column,value', [('Exposure', 0), ('Exposure', 1.1), ('Density', np.inf), ('IDpol', 1.5)])
def test_invalid_policy_values(column, value):
    f, s = synthetic_data(100, 123)
    if column in ('IDpol', 'Density'):
        f[column] = f[column].astype(float)
    f.loc[0, column] = value
    with pytest.raises(ValueError):
        load_joined(f, s)


def test_schema_and_claim_validation():
    f, s = synthetic_data(100, 123)
    with pytest.raises(ValueError, match='Missing columns'):
        load_joined(f.drop(columns='Exposure'), s)
    s.loc[0, 'ClaimAmount'] = np.inf
    with pytest.raises(ValueError, match='finite and positive'):
        load_joined(f, s)


def test_claim_counts_checked_by_policy_not_just_total():
    f, s = synthetic_data(6500, 123)
    joined, linked, _ = load_joined(f, s)
    train, test, _ = prepare(joined, linked, seed=123)
    positive = train.index[train.ClaimNb > 0][0]
    zero = train.index[train.ClaimNb == 0][0]
    train.loc[positive, 'ClaimNb'] -= 1
    train.loc[zero, 'ClaimNb'] += 1
    with pytest.raises(ValueError, match='by policy'):
        add_fold_claim_targets(train, test, linked)


def test_unidentified_fit_and_unknown_factor_fail():
    import statsmodels.formula.api as smf
    import statsmodels.api as sm
    from src.models import fit_glm, get_coefficient
    frame = pd.DataFrame({'y': [1, 2, 1, 3], 'x': [1, 2, 3, 4]})
    frame['duplicate'] = frame.x
    with pytest.raises(ValueError, match='rank deficient'):
        fit_glm(smf.glm('y ~ x + duplicate', data=frame, family=sm.families.Poisson()))
    f, s = synthetic_data(2500, 77)
    joined, linked, _ = load_joined(f, s)
    train, _, decisions = prepare(joined, linked, seed=77)
    model, _ = model_frequency(train, decisions['references'])
    with pytest.raises(KeyError):
        get_coefficient(model, 'RegionGroup', 'Unknown', decisions['references']['RegionGroup'])
