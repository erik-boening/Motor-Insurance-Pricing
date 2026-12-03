"""Fixed reduced tariff with a frequency-dependent excess component."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import chi2

from .calculator import build_current_calculator
from .evaluation import equal_exposure_groups, metrics
from .load import load_joined
from .models import FREQUENCY, SEVERITY, coefficient_export, fit_component, tariff_table, premium_components
from .prepare import prepare, age_band, validate_tariff_inputs
from .presentation import lift_svg
from .synthetic import synthetic_data, oracle


def fit_tariff(train, decisions):
    refs = decisions['references']
    frequency = fit_component(train, refs, FREQUENCY, 'frequency')
    severity = fit_component(train, refs, SEVERITY, 'severity')
    factors, old = tariff_table(frequency, severity, train, decisions)
    factors = factors.loc[factors.merkmal.isin(FREQUENCY)].copy()
    factors = factors.drop(columns=['kombinierter_faktor', 'hinweis'])
    meta = {key: old[key] for key in ('base_frequency', 'base_severity', 'calibration_body')}
    meta.update(excess_per_claim=float(train.ExcessAmount.sum()/train.ClaimNb.sum()),
                cap=decisions['severity_cap_eur'], quantile=decisions['severity_quantile_train'],
                age_reference=refs['DrivAgeBand'], train_claims=int(train.ClaimNb.sum()))
    return frequency, severity, factors, meta


def predict(frequency, severity, frame, meta):
    validate_tariff_inputs(frame)
    if not (frame.DrivAgeBand.astype(str) == age_band(frame.DrivAge)).all():
        raise ValueError('Age band does not match driver age')
    rate = np.asarray(frequency.predict(frame))
    mean = np.asarray(severity.predict(frame))
    body, tail = premium_components(rate, mean, meta['calibration_body'], meta['excess_per_claim'])
    return rate, mean, body, tail


def profile_comparison(frequency, severity, train, meta):
    """Compare fitted and true annual means at BM=100, density=100."""
    ages = {'18-20': 19, '21-25': 23, '26-30': 28, '31-40': 35,
            '41-50': 45, '51-60': 55, '61-70': 65, '71+': 75}
    levels = train.DrivAgeBand.cat.categories
    bands = [band for band in ages if band in levels]
    frame = pd.DataFrame({'DrivAgeBand': pd.Categorical(bands, categories=levels),
                          'DrivAge': [ages[band] for band in bands],
                          'BonusMalus': 100, 'Density': 100,
                          'BonusMalusStep': 0., 'logDensityCentered': 0.})
    rate, mean, body, tail = predict(frequency, severity, frame, meta)
    truth, truth_tail = oracle(frame, meta['cap'])
    # Total mean severity of the simulated two-component Gamma mixture.
    true_mean = 3600 * (1 + .15 * (frame.DrivAge.to_numpy() < 26)) * 1.138
    true_rate = truth / true_mean
    return pd.DataFrame({'age_band': bands, 'representative_age': frame.DrivAge,
                         'frequency_est': rate, 'frequency_true': true_rate,
                         'severity_capped_est': mean,
                         'severity_capped_true': (truth - truth_tail) / true_rate,
                         'premium_est': body + tail, 'premium_true': truth,
                         'relative_error': (body + tail) / truth - 1})


def run(output, n=6500, seed=123):
    output = Path(output)
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError('Choose an empty output directory')
    raw, claims = synthetic_data(n, seed)
    joined, claims, _ = load_joined(raw, claims)
    train, test, decisions = prepare(joined, claims, seed=seed)
    frequency, severity, factors, meta = fit_tariff(train, decisions)
    coefficients = pd.concat([coefficient_export(frequency, 'frequency'),
                              coefficient_export(severity, 'severity')], ignore_index=True)
    result = {'SYNTHETIC_TEST_ONLY': True, 'model': 'reduced_per_claim_v1', 'seed': seed,
              'generated_policies': n, 'frequency_features': list(FREQUENCY),
              'severity_features': list(SEVERITY), 'tariff': meta, 'metrics': {}}
    for name, frame in [('train', train), ('test', test)]:
        e, loss, count = (frame[c].to_numpy() for c in ('Exposure', 'ClaimAmount', 'ClaimNb'))
        rate, _, body, tail = predict(frequency, severity, frame, meta)
        truth, _ = oracle(frame, meta['cap'])
        scores = metrics(e, loss, count, rate, body+tail, truth)
        result['metrics'][name] = dict(scores, policies=len(frame), observed_claims=int(count.sum()),
            observed_loss=float(loss.sum()), expected_count=float(np.dot(e, rate)),
            expected_body=float(np.dot(e, body)), expected_tail=float(np.dot(e, tail)))
    rate, _, body, tail = predict(frequency, severity, test, meta)
    lift = equal_exposure_groups(test, rate)
    k, e = lift.observed_claims, lift.risk_years
    lift['lower95'] = np.where(k > 0, chi2.ppf(.025, 2*k)/2, 0)/e
    lift['upper95'] = chi2.ppf(.975, 2*(k+1))/(2*e)
    output.mkdir(parents=True, exist_ok=True)
    (output/'SYNTHETIC_metrics.json').write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
    factors.to_csv(output/'SYNTHETIC_tariff.csv', index=False)
    coefficients.to_csv(output/'SYNTHETIC_coefficients.csv', index=False)
    lift.to_csv(output/'SYNTHETIC_lift.csv', index=False)
    (output/'SYNTHETIC_lift.svg').write_text(lift_svg(lift, seed), encoding='utf-8')
    profile_comparison(frequency, severity, train, meta).to_csv(output/'SYNTHETIC_oracle_profiles.csv', index=False)
    build_current_calculator(factors, meta, coefficients, output/'SYNTHETIC_calculator.xlsx', seed, n)
    return result
