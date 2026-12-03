"""Export the actual TRAIN-selected GLMs as separate multiplicative factors."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import chi2

from .age_selection import CUTS, design_blocks, matrix, select
from .evaluation import equal_exposure_groups, metrics
from .load import load_joined
from .models import premium_components
from .prepare import CATEGORICAL, NUMERIC, age_band, prepare, validate_tariff_inputs
from .presentation import lift_svg
from .synthetic import oracle, synthetic_data
from .tariff_workbook import export_tariff_workbook


def component_factors(candidate, model, train):
    columns, cut = candidate
    params = np.asarray(model.params)
    factors = {}
    index = 1
    for col in columns:
        if col == 'DrivAgeBand' and cut is not None:
            factors[col] = {'cut': cut, 'above': float(np.exp(params[index]))}
            index += 1
        elif col in CATEGORICAL:
            levels = list(train[col].cat.categories)
            factors[col] = dict(zip(levels, np.exp(np.r_[0., params[index:index+len(levels)-1]]).tolist(), strict=True))
            index += len(levels)-1
        elif col in NUMERIC:
            factors[col] = float(np.exp(params[index] * (np.log(2) if col == 'logDensityCentered' else 1.)))
            index += 1
        else:
            raise ValueError(f'Unsupported term: {col}')
    if index != len(params):
        raise ValueError('Coefficient layout mismatch')
    return {'base': float(np.exp(params[0])), 'factors': factors, 'columns': list(columns), 'cut': cut}


def factor_table(frequency, severity):
    models = (frequency, severity)
    boundaries = set()
    for component in models:
        if 'DrivAgeBand' in component['columns']:
            boundaries.update(CUTS if component['cut'] is None else [component['cut']])
    starts = [18] + [cut+1 for cut in sorted(boundaries)]
    rows = []
    for age in starts:
        band = age_band(pd.Series([age])).iloc[0]
        vals = []
        for model in models:
            f = model['factors'].get('DrivAgeBand')
            if f is None:
                factor = 1.
            elif model['cut'] is not None:
                factor = f['above'] if age > f['cut'] else 1.
            else:
                factor = f[band]
            vals.append(factor)
        rows.append(('DrivAge', age, *vals))
    for col in CATEGORICAL[1:]:
        levels = next((model['factors'][col] for model in models if col in model['columns']), None)
        if levels is not None:
            for level in levels:
                rows.append((col, level, *(model['factors'].get(col, {}).get(level, 1.) for model in models)))
    for col in NUMERIC:
        rows.append((col, 'unit', *(model['factors'].get(col, 1.) for model in models)))
    table = pd.DataFrame(rows, columns=['feature', 'level', 'frequency_factor', 'severity_factor'])
    if not np.isfinite(table.iloc[:, 2:].to_numpy()).all() or (table.iloc[:, 2:] <= 0).any().any():
        raise ValueError('Invalid exported factors')
    return table


def predict_factors(frame, tariff, meta):
    validate_tariff_inputs(frame)
    age = frame.DrivAge.to_numpy(dtype=float)
    values = np.tile([meta['base_frequency'], meta['base_severity']], (len(frame), 1))
    for feature, rows in tariff.groupby('feature', sort=False):
        f = rows[['frequency_factor', 'severity_factor']].to_numpy(dtype=float)
        if feature == 'DrivAge':
            starts = rows.level.to_numpy(dtype=int)
            values *= f[np.searchsorted(starts, age, side='right')-1]
        elif feature in NUMERIC:
            if feature == 'BonusMalusStep':
                power = (frame.BonusMalus.to_numpy(dtype=float).clip(50, 150) - 100) / 10
            else:
                power = np.log2(frame.Density.to_numpy(dtype=float) / 100)
            values *= f[0] ** power[:, None]
        else:
            index = pd.Index(rows.level).get_indexer(frame[feature].astype(str))
            if (index < 0).any():
                raise ValueError(f'Unknown tariff class: {feature}')
            values *= f[index]
    rate, mean = values.T
    body, tail = premium_components(rate, mean, meta['calibration_body'], meta['excess_per_claim'])
    return rate, mean, body, tail


def fit_selected(train, claims, decisions, seed):
    winners, rejected = select(train, claims, seed, comparison=False)
    (fc, fm), (sc, sm) = winners['cv_merged']
    blocks = design_blocks(train)
    rate = fm.predict(matrix(blocks, fc))
    mean = sm.predict(matrix(blocks, sc))
    f, s = component_factors(fc, fm, train), component_factors(sc, sm, train)
    meta = {'model': 'age_selected_per_claim_v2', 'base_frequency': f['base'], 'base_severity': s['base'],
            'frequency_features': f['columns'], 'severity_features': s['columns'],
            'frequency_cut': f['cut'], 'severity_cut': s['cut'], 'parameters': len(fm.params)+len(sm.params),
            'calibration_body': float(train.CappedAmount.sum()/np.dot(train.Exposure, rate*mean)),
            'excess_per_claim': float(train.ExcessAmount.sum()/train.ClaimNb.sum()),
            'cap': decisions['severity_cap_eur'], 'quantile': decisions['severity_quantile_train'],
            'train_claims': int(train.ClaimNb.sum()), 'rejected': rejected}
    return factor_table(f, s), meta, ((fc, fm), (sc, sm))


def check_predictions(frame, tariff, meta, fits):
    rate, mean, body, tail = predict_factors(frame, tariff, meta)
    blocks = design_blocks(frame)
    for actual, (candidate, model) in zip((rate, mean), fits, strict=True):
        np.testing.assert_allclose(actual, model.predict(matrix(blocks, candidate)), rtol=1e-10, atol=1e-10)
    return rate, mean, body, tail


def run(output, n=6500, seed=123):
    output = Path(output)
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError('Choose an empty output directory')
    raw, claims = synthetic_data(n, seed)
    joined, claims, _ = load_joined(raw, claims)
    train, test, decisions = prepare(joined, claims, seed=seed)
    tariff, meta, fits = fit_selected(train, claims, decisions, seed)
    result = {'SYNTHETIC_TEST_ONLY': True, 'seed': seed, 'generated_policies': n, 'tariff': meta, 'metrics': {}}
    for name, frame in [('train', train), ('test', test)]:
        rate, _, body, tail = check_predictions(frame, tariff, meta, fits)
        expected = float(np.dot(frame.Exposure, body+tail))
        truth, _ = oracle(frame, meta['cap'])
        scores = metrics(frame.Exposure.to_numpy(), frame.ClaimAmount.to_numpy(), frame.ClaimNb.to_numpy(), rate, body+tail, truth)
        result['metrics'][name] = dict(scores, policies=len(frame), observed_loss=float(frame.ClaimAmount.sum()),
            expected_loss=expected, expected_count=float(np.dot(frame.Exposure, rate)),
            observed_count=int(frame.ClaimNb.sum()))
    rate, _, _, _ = predict_factors(test, tariff, meta)
    lift = equal_exposure_groups(test, rate)
    k, e = lift.observed_claims, lift.risk_years
    lift['lower95'] = np.where(k > 0, chi2.ppf(.025, 2*k)/2, 0)/e
    lift['upper95'] = chi2.ppf(.975, 2*(k+1))/(2*e)
    profile = pd.DataFrame({'DrivAge': range(18, 80), 'BonusMalus': 100, 'Density': 100, 'Exposure': 1.})
    for col in CATEGORICAL[1:]:
        profile[col] = decisions['references'][col]
    rate, mean, body, tail = predict_factors(profile, tariff, meta)
    truth, _ = oracle(profile, meta['cap'])
    profiles = pd.DataFrame({'age': profile.DrivAge, 'frequency': rate, 'capped_severity': mean,
                             'premium': body+tail, 'oracle': truth, 'relative_error': (body+tail)/truth-1})
    output.mkdir(parents=True, exist_ok=True)
    tariff.to_csv(output/'SYNTHETIC_tariff.csv', index=False)
    lift.to_csv(output/'SYNTHETIC_lift.csv', index=False)
    (output/'SYNTHETIC_lift.svg').write_text(lift_svg(lift, seed), encoding='utf-8')
    coefficients = []
    for component, (candidate, model) in zip(('frequency', 'severity'), fits, strict=True):
        columns, cut = candidate
        terms = ['Intercept']
        for col in columns:
            if col == 'DrivAgeBand' and cut is not None:
                terms.append(f'DrivAge>{cut}')
            elif col in CATEGORICAL:
                terms.extend(f'{col}={level}' for level in train[col].cat.categories[1:])
            else:
                terms.append(col)
        ci = model.conf_int()
        coefficients.append(pd.DataFrame({'component': component, 'term': terms, 'beta': model.params,
                                          'factor': np.exp(model.params), 'lower95': np.exp(ci[:,0]),
                                          'upper95': np.exp(ci[:,1]), 'p_value': model.pvalues}))
    coefficient_table = pd.concat(coefficients, ignore_index=True)
    coefficient_table.to_csv(output/'SYNTHETIC_coefficients.csv', index=False)
    profiles.to_csv(output/'SYNTHETIC_oracle_profiles.csv', index=False)
    (output/'SYNTHETIC_metrics.json').write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
    export_tariff_workbook(tariff, result, coefficient_table, output/'SYNTHETIC_calculator.xlsx')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    parser.add_argument('--n', type=int, default=6500)
    parser.add_argument('--seed', type=int, default=123)
    args = parser.parse_args()
    if args.n < 2000:
        parser.error('Use at least 2000 policies')
    print(json.dumps(run(args.output, args.n, args.seed), indent=2))


if __name__ == '__main__':
    main()
