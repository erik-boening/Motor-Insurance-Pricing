"""Select frequency and severity models using training-only cross-validation."""
import argparse
import json
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import mean_gamma_deviance, mean_poisson_deviance
from sklearn.model_selection import KFold
from statsmodels.tools.sm_exceptions import PerfectSeparationError

from .models import coefficient_export, fit_component, tariff_table, FREQUENCY
from .prepare import (CATEGORICAL, NUMERIC, DEFAULT_MIN_EXPOSURE, DEFAULT_QUANTILE,
                      add_fold_claim_targets, fold_preprocessing, prepare)
from .load import load_joined
from .synthetic import synthetic_data

CORE = FREQUENCY
FEATURES = tuple(CATEGORICAL + NUMERIC)
# Include null, individual effects, core subsets, one-at-a-time additions and full model.
CANDIDATES = ((), *((feature,) for feature in FEATURES), *combinations(CORE, 2),
              ('DrivAgeBand', 'VehBrandGroup'),
              ('DrivAgeBand', 'BonusMalusStep', 'VehBrandGroup'),
              CORE, *(CORE + (feature,) for feature in FEATURES if feature not in CORE),
              FEATURES)


def candidate_name(columns):
    return '+'.join(columns) or 'Null'


def validation_score(model, frame, component):
    if component == 'frequency':
        expected = model.predict(frame) * frame.Exposure
        return mean_poisson_deviance(frame.ClaimNb, expected), len(frame)
    positive = frame.loc[frame.ClaimNb > 0]
    return (mean_gamma_deviance(positive.AvgClaimCapped, model.predict(positive),
                                sample_weight=positive.ClaimNb), int(positive.ClaimNb.sum()))


def select_models(train, claims, *, seed=123, n_folds=5, quantile=DEFAULT_QUANTILE,
                  min_exposure=DEFAULT_MIN_EXPOSURE):
    """Rank candidates by pooled out-of-fold deviance; refit winners on TRAIN."""
    if train.IDpol.duplicated().any() or not 2 <= n_folds <= len(train):
        raise ValueError('Require unique policies and a valid number of folds')
    # Canonical policy ordering makes seeded folds independent of input row order.
    train = train.sort_values('IDpol').reset_index(drop=True)
    claims = claims.loc[claims.IDpol.isin(train.IDpol)]
    folds = []
    for fold, (i, j) in enumerate(KFold(n_folds, shuffle=True, random_state=seed).split(train), 1):
        fit, valid, refs, _ = fold_preprocessing(train.iloc[i], train.iloc[j], min_exposure, min_exposure)
        fit, valid, cap = add_fold_claim_targets(fit, valid, claims, quantile)
        if fit.ClaimNb.sum() == 0 or valid.ClaimNb.sum() == 0:
            raise ValueError(f'Fold {fold} has no training or validation claims')
        folds.append((fold, fit, valid, refs, cap))
    full, _, refs, _ = fold_preprocessing(train, train.iloc[:0], min_exposure, min_exposure)
    full, _, _ = add_fold_claim_targets(full, full.iloc[:0], claims, quantile)
    detail, summary, winners = [], [], {}
    for component in ('frequency', 'severity'):
        fitted = {}
        rows = []
        for columns in CANDIDATES:
            name = candidate_name(columns)
            scores, weights, errors = [], [], []
            for fold, fit, valid, fold_refs, cap in folds:
                row = {'component': component, 'candidate': name, 'fold': fold,
                       'cap': cap, 'deviance': np.nan, 'weight': 0, 'error': ''}
                try:
                    model = fit_component(fit, fold_refs, columns, component)
                    score, weight = validation_score(model, valid, component)
                    if not np.isfinite(score):
                        raise ValueError('Nonfinite validation deviance')
                    scores.append(float(score))
                    weights.append(weight)
                    row.update(deviance=score, weight=weight)
                except (ValueError, np.linalg.LinAlgError, PerfectSeparationError) as exc:
                    row['error'] = str(exc)
                    errors.append(f'fold {fold}: {exc}')
                detail.append(row)
            aic, parameters = np.nan, np.nan
            try:
                model = fit_component(full, refs, columns, component)
                fitted[name] = model
                aic, parameters = float(model.aic), len(model.params)
            except (ValueError, np.linalg.LinAlgError, PerfectSeparationError) as exc:
                errors.append(f'full train: {exc}')
            rows.append({'component': component, 'candidate': name, 'parameters': parameters,
                         'train_aic': aic, 'cv_deviance': np.average(scores, weights=weights) if not errors else np.nan,
                         'successful_folds': len(scores), 'error': '; '.join(errors)})
        ranking = pd.DataFrame(rows).sort_values(['cv_deviance', 'parameters', 'candidate'], na_position='last')
        if ranking.cv_deviance.isna().all():
            raise ValueError(f'No valid {component} candidate')
        selected = ranking.iloc[0].candidate
        ranking['selected'] = ranking.candidate.eq(selected)
        winners[component] = fitted[selected]
        summary.append(ranking)
    return winners['frequency'], winners['severity'], pd.concat(summary, ignore_index=True), pd.DataFrame(detail)


def run(output, n=6500, seed=123):
    output = Path(output)
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError('Choose an empty output directory')
    freq, claims = synthetic_data(n, seed)
    joined, claims, _ = load_joined(freq, claims)
    train, _, decisions = prepare(joined, claims, seed=seed)
    frequency, severity, ranking, folds = select_models(train, claims, seed=seed)
    tariff, meta = tariff_table(frequency, severity, train, decisions)
    output.mkdir(parents=True, exist_ok=True)
    ranking.to_csv(output / 'selection.csv', index=False)
    folds.to_csv(output / 'folds.csv', index=False)
    tariff.to_csv(output / 'candidate_tariff.csv', index=False)
    pd.concat([coefficient_export(frequency, 'frequency'), coefficient_export(severity, 'severity')],
              ignore_index=True).to_csv(output / 'coefficients.csv', index=False)
    result = {'seed': seed, 'train_policies': len(train), 'train_claims': int(train.ClaimNb.sum()),
              'cap': decisions['severity_cap_eur'], 'tail': meta['tail_surcharge_eur'],
              'selection': ranking.loc[ranking.selected, ['component', 'candidate', 'cv_deviance']].to_dict('records')}
    (output / 'summary.json').write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', default='results/selection')
    parser.add_argument('--n', type=int, default=6500)
    parser.add_argument('--seed', type=int, default=123)
    args = parser.parse_args()
    print(json.dumps(run(args.output, args.n, args.seed), indent=2))


if __name__ == '__main__':
    main()
