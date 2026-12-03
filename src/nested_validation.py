"""Historical TRAIN-only cross-validation of cap and severity candidates."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import mean_gamma_deviance, mean_poisson_deviance, mean_tweedie_deviance
from sklearn.model_selection import KFold

from .models import FREQ_STEPS, SEV_STEPS, fit_component
from .prepare import DEFAULT_MIN_EXPOSURE, fold_preprocessing, add_fold_claim_targets

DEFAULT_QUANTILES = (0.99, 0.995, 0.999)
DEFAULT_STEPS = tuple(range(len(SEV_STEPS)))


def inner_cv(outer_train: pd.DataFrame, raw_claims: pd.DataFrame, *,
             n_folds: int = 3, seed: int = 20261109,
             quantiles=DEFAULT_QUANTILES, severity_steps=DEFAULT_STEPS,
             min_region_exposure: float = DEFAULT_MIN_EXPOSURE, min_brand_exposure: float = DEFAULT_MIN_EXPOSURE,
             tweedie_power: float = 1.5):
    """Jointly compare cap quantiles and Gamma steps using pure-premium deviance.

    Each candidate gets predictions on identical validation policies within a
    fold. Scores are exposure-weighted Tweedie deviance (power 1<p<2) of
    annualized observed losses vs annual premium predictions. Poisson/Gamma
    deviance and total A/E are diagnostics, *not* combined in the ranking.
    """
    if n_folds < 2 or n_folds > len(outer_train):
        raise ValueError('Invalid number of folds')
    if not 1 < tweedie_power < 2:
        raise ValueError('Pure-premium Tweedie power must be strictly between 1 and 2')
    if outer_train.IDpol.duplicated().any() or outer_train.Exposure.le(0).any():
        raise ValueError('Require unique policy IDs and strictly positive exposures')
    if not {'Region', 'VehBrand', 'ClaimNb', 'ClaimAmount'}.issubset(outer_train.columns):
        raise ValueError('Missing original features / claim columns')
    if not len(quantiles) or not len(severity_steps):
        raise ValueError('At least one cap and one Gamma step are required')
    if any(not (0 < q < 1) for q in quantiles):
        raise ValueError('Quantiles must be strictly between 0 and 1')
    if any(step not in range(len(SEV_STEPS)) for step in severity_steps):
        raise ValueError('Invalid Gamma model step')
    # Only the caller-supplied outer TRAIN population enters the fold iterator.
    all_claims = raw_claims.loc[raw_claims.IDpol.isin(outer_train.IDpol)]
    if len(all_claims) != int(outer_train.ClaimNb.sum()):
        raise ValueError('Outer TRAIN claim counts do not match raw individual claims')
    rows = []
    split = KFold(n_splits=n_folds, shuffle=True, random_state=seed)
    for fold, (fit_indices, valid_indices) in enumerate(split.split(outer_train), start=1):
        fit = outer_train.iloc[fit_indices].copy()
        valid = outer_train.iloc[valid_indices].copy()
        if not set(fit.IDpol).isdisjoint(valid.IDpol):
            raise ValueError('Policy-level leakage between inner folds')
        fit, valid, refs, _ = fold_preprocessing(
            fit, valid, min_region_exposure, min_brand_exposure,
        )
        # FREQ_STEPS[-1] is the original full Poisson specification. It has
        # identical predictors within all cap/Gamma candidates in this fold.
        frequency = fit_component(fit, refs, FREQ_STEPS[-1], 'frequency')
        rate_fit = np.asarray(frequency.predict(fit), dtype=float)
        rate_valid = np.asarray(frequency.predict(valid), dtype=float)
        expected_counts = rate_valid * valid.Exposure.to_numpy(dtype=float)
        freq_deviance = float(mean_poisson_deviance(valid.ClaimNb, expected_counts))
        for q in quantiles:
            fit_q, valid_q, cap = add_fold_claim_targets(fit, valid, all_claims, q)
            fit_sev = fit_q.loc[(fit_q.ClaimNb > 0) & (fit_q.AvgClaimCapped > 0)]
            valid_sev = valid_q.loc[(valid_q.ClaimNb > 0) & (valid_q.AvgClaimCapped > 0)]
            if len(fit_sev) < 20 or valid_sev.empty:
                raise ValueError('Insufficient positive-claim policies in a fold')
            tail_rate = float(fit_q.ExcessAmount.sum() / fit_q.Exposure.sum())
            for step in severity_steps:
                fitted = fit_component(fit_sev, refs, SEV_STEPS[step], 'severity')
                sev_fit = np.asarray(fitted.predict(fit_q), dtype=float)
                sev_valid = np.asarray(fitted.predict(valid_q), dtype=float)
                uncalibrated_fit = rate_fit * sev_fit
                body_calibration = float(
                    fit_q.CappedAmount.sum() /
                    np.dot(uncalibrated_fit, fit_q.Exposure.to_numpy(dtype=float))
                )
                annual_premium = rate_valid * sev_valid * body_calibration + tail_rate
                if not np.isfinite(annual_premium).all() or (annual_premium <= 0).any():
                    raise ValueError('Nonfinite or nonpositive pure premium predictions')
                exposure = valid_q.Exposure.to_numpy(dtype=float)
                actual_annual = valid_q.ClaimAmount.to_numpy(dtype=float) / exposure
                pure_dev = float(mean_tweedie_deviance(
                    actual_annual, annual_premium, power=tweedie_power,
                    sample_weight=exposure,
                ))
                severity_dev = float(mean_gamma_deviance(
                    valid_sev.AvgClaimCapped.to_numpy(),
                    np.asarray(fitted.predict(valid_sev), dtype=float),
                    sample_weight=valid_sev.ClaimNb.to_numpy(),
                ))
                observed = float(valid_q.ClaimAmount.sum())
                predicted = float(np.dot(annual_premium, exposure))
                rows.append({
                    'fold': fold, 'cap_quantile': float(q), 'gamma_step': int(step),
                    'gamma_variables': '+'.join(SEV_STEPS[step]) or 'Null',
                    'cap_eur_fit_only': cap, 'tail_eur_per_risk_year_fit_only': tail_rate,
                    'body_calibration_fit_only': body_calibration,
                    'n_fit_policies': len(fit_q), 'n_valid_policies': len(valid_q),
                    'fit_exposure': float(fit_q.Exposure.sum()),
                    'valid_exposure': float(valid_q.Exposure.sum()),
                    'valid_claims': int(valid_q.ClaimNb.sum()),
                    'valid_observed_claim_eur': observed,
                    'valid_predicted_claim_eur': predicted,
                    'valid_ae_claim_eur': observed / predicted,
                    'valid_tweedie_deviance': pure_dev,
                    'valid_gamma_deviance': severity_dev,
                    'valid_poisson_deviance': freq_deviance,
                })
    detailed = pd.DataFrame(rows)
    ranking = detailed.groupby(['cap_quantile', 'gamma_step', 'gamma_variables'],
                               as_index=False, sort=True).agg(
        mean_tweedie_deviance=('valid_tweedie_deviance', 'mean'),
        sd_tweedie_deviance=('valid_tweedie_deviance', 'std'),
        mean_gamma_deviance=('valid_gamma_deviance', 'mean'),
        mean_ae_claim_eur=('valid_ae_claim_eur', 'mean'),
        mean_cap_eur=('cap_eur_fit_only', 'mean'),
        mean_tail_rate_eur=('tail_eur_per_risk_year_fit_only', 'mean'),
        folds=('fold', 'nunique'),
    ).sort_values(['mean_tweedie_deviance', 'cap_quantile', 'gamma_step'],
                  kind='stable').reset_index(drop=True)
    ranking.insert(0, 'rank', np.arange(1, len(ranking) + 1))
    return detailed, ranking


