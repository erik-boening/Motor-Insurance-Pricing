"""Shared preprocessing for the outer split and inner validation folds."""
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

CATEGORICAL = ['DrivAgeBand', 'VehAgeBand', 'VehPowerBand', 'VehGas',
               'RegionGroup', 'VehBrandGroup']
NUMERIC = ['BonusMalusStep', 'logDensityCentered']
GROUPS = [('Region', 'RegionGroup'), ('VehBrand', 'VehBrandGroup')]
DEFAULT_MIN_EXPOSURE = 40.0
DEFAULT_QUANTILE = .995


def validate_tariff_inputs(frame):
    for col, lower, upper in [('DrivAge', 18, 79), ('BonusMalus', 50, 160), ('Density', 5, 9999)]:
        values = pd.to_numeric(frame[col], errors='raise')
        if not np.isfinite(values).all() or not values.between(lower, upper).all():
            raise ValueError(f'{col} outside synthetic tariff domain')
        if col == 'DrivAge' and not values.mod(1).eq(0).all():
            raise ValueError('DrivAge must be integer')
    if 'Exposure' in frame:
        exposure = pd.to_numeric(frame.Exposure, errors='raise')
        if not np.isfinite(exposure).all() or not ((exposure > 0) & (exposure <= 1)).all():
            raise ValueError('Exposure outside tariff domain')


def age_band(age):
    return pd.cut(age, [17, 20, 25, 30, 40, 50, 60, 70, np.inf],
                  labels=['18-20', '21-25', '26-30', '31-40', '41-50', '51-60', '61-70', '71+']).astype(str)


def feature_engineering(df):
    validate_tariff_inputs(df)
    df = df.copy()
    df['DrivAgeBand'] = age_band(df.DrivAge)
    df['VehAgeBand'] = pd.cut(df.VehAge, [-1, 0, 3, 7, 12, np.inf],
                              labels=['0', '1-3', '4-7', '8-12', '13+']).astype(str)
    df['VehPowerBand'] = pd.cut(df.VehPower, [-np.inf, 5, 7, 9, np.inf],
                                labels=['<=5', '6-7', '8-9', '10+']).astype(str)
    df['VehGas'] = df.VehGas.replace({'Regular': 'Benzin'})
    df['BonusMalusStep'] = (df.BonusMalus.clip(50, 150) - 100) / 10
    df['logDensityCentered'] = np.log(df.Density.clip(lower=1) / 100)
    return df


def fit_features(frame, min_region_exposure=DEFAULT_MIN_EXPOSURE,
                 min_brand_exposure=DEFAULT_MIN_EXPOSURE):
    if not all(np.isfinite(t) and t >= 0 for t in (min_region_exposure, min_brand_exposure)):
        raise ValueError('Exposure thresholds must be finite and nonnegative')
    fit = feature_engineering(frame)
    groupmaps = {}
    for (original, grouped), threshold in zip(GROUPS, (min_region_exposure, min_brand_exposure)):
        exposure = fit.groupby(original, observed=True).Exposure.sum()
        kept = exposure.index[exposure >= threshold].tolist()
        groupmaps[grouped] = kept
        fit[grouped] = fit[original].where(fit[original].isin(kept), 'Sonstige')
    references, levels = {}, {}
    for col in CATEGORICAL:
        exposure = fit.groupby(col, observed=True).Exposure.sum()
        if exposure.empty:
            raise ValueError(f'No training observations for {col}')
        ref = str(exposure.sort_values(ascending=False, kind='stable').index[0])
        references[col] = ref
        levels[col] = [ref] + sorted(set(fit[col].astype(str)) - {ref})
    return references, groupmaps, levels


def transform_features(frame, state):
    references, groupmaps, levels = state
    result = feature_engineering(frame)
    for original, grouped in GROUPS:
        result[grouped] = result[original].where(result[original].isin(groupmaps[grouped]), 'Sonstige')
    for col in CATEGORICAL:
        values = result[col].astype(str)
        if col == 'DrivAgeBand' and not values.isin(levels[col]).all():
            raise ValueError('Age band absent from training')
        fallback = 'Sonstige' if 'Sonstige' in levels[col] else references[col]
        result[col] = pd.Categorical(values.where(values.isin(levels[col]), fallback), categories=levels[col])
    return result


def fold_preprocessing(fit, valid, min_region_exposure=DEFAULT_MIN_EXPOSURE,
                       min_brand_exposure=DEFAULT_MIN_EXPOSURE):
    state = fit_features(fit, min_region_exposure, min_brand_exposure)
    return transform_features(fit, state), transform_features(valid, state), state[0], state[1]


def add_fold_claim_targets(fit, valid, raw_claims, quantile=DEFAULT_QUANTILE):
    if not 0 < quantile < 1:
        raise ValueError('Quantile must be strictly between 0 and 1')
    fit_claims = raw_claims.loc[raw_claims.IDpol.isin(fit.IDpol)]
    if fit_claims.empty:
        raise ValueError('No positive training claims')
    cap = float(np.quantile(fit_claims.ClaimAmount, quantile))
    if not np.isfinite(cap) or cap <= 0:
        raise ValueError('Invalid claim cap')
    result = []
    for frame in (fit, valid):
        claims = raw_claims.loc[raw_claims.IDpol.isin(frame.IDpol)].copy()
        counts = frame.IDpol.map(claims.groupby('IDpol').size()).fillna(0)
        if not np.array_equal(counts.to_numpy(), frame.ClaimNb.to_numpy()):
            raise ValueError('Claim count mismatch by policy')
        claims['CappedAmount'] = np.minimum(claims.ClaimAmount, cap)
        claims['ExcessAmount'] = np.maximum(claims.ClaimAmount - cap, 0)
        grouped = claims.groupby('IDpol')[['CappedAmount', 'ExcessAmount']].sum()
        output = frame.copy()
        for col in grouped.columns:
            output[col] = output.IDpol.map(grouped[col]).fillna(0.)
        output['ClaimAmount'] = output.CappedAmount + output.ExcessAmount
        output['AvgClaimCapped'] = output.CappedAmount / output.ClaimNb.clip(lower=1)
        if not np.isclose(output.ClaimAmount.sum(), claims.ClaimAmount.sum(), rtol=1e-10):
            raise ValueError('Claim totals do not reconcile')
        result.append(output)
    return result[0], result[1], cap


def prepare(merged, claims, seed=20261109, min_region_exposure=DEFAULT_MIN_EXPOSURE,
            min_brand_exposure=DEFAULT_MIN_EXPOSURE, quantile=DEFAULT_QUANTILE):
    if merged.IDpol.duplicated().any():
        raise ValueError('Policy IDs must be unique')
    # Membership depends on policy IDs and the seed, never on claim outcomes.
    ids_train, ids_test = train_test_split(np.sort(merged.IDpol.to_numpy()), test_size=.20, random_state=seed)
    train = merged.loc[merged.IDpol.isin(ids_train)].copy()
    test = merged.loc[merged.IDpol.isin(ids_test)].copy()
    train, test, references, groupmaps = fold_preprocessing(train, test, min_region_exposure, min_brand_exposure)
    train, test, cap = add_fold_claim_targets(train, test, claims, quantile)
    decisions = {'seed': seed, 'train_share': .8, 'severity_quantile_train': quantile,
                 'severity_cap_eur': cap, 'bonus_malus_cap': 150, 'bonus_malus_unit': 10,
                 'log_density_reference': 100., 'min_region_exposure': min_region_exposure,
                 'min_brand_exposure': min_brand_exposure, 'references': references,
                 'groupmaps': groupmaps, 'train_n': len(train), 'test_n': len(test),
                 'train_exposure': float(train.Exposure.sum()), 'test_exposure': float(test.Exposure.sum())}
    return train, test, decisions
