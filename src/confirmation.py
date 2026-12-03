"""Compare fixed tariffs on fresh simulated portfolios."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy.stats import t

from .load import load_joined
from .models import FREQ_STEPS, SEV_STEPS, FREQUENCY, SEVERITY, fit_component, fit_glm, tariff_table, premium_components
from .prepare import prepare
from .synthetic import synthetic_data, oracle
from .tail_study import credibility, excess_mean
from .evaluation import concentration, metrics
from .study_summary import write_rmse_summaries

SIZES = (6500, 25000, 100000)
REPETITIONS = 300
REFERENCE_SEED = 20_260_001


def recovery(train):
    """Known mean structure; diagnostic fits, not tariff candidates."""
    frame = train.assign(young=(train.DrivAge < 26).astype(int),
                         bm=(train.BonusMalus-100)/10, density=np.log(train.Density/100))
    fm = fit_glm(smf.glm('ClaimNb ~ young + bm + density', data=frame,
                         family=sm.families.Poisson(), offset=np.log(frame.Exposure)))
    positive = frame.loc[frame.ClaimNb > 0].copy()
    positive['mean_loss'] = positive.ClaimAmount / positive.ClaimNb
    gm = fit_glm(smf.glm('mean_loss ~ young', data=positive,
                         family=sm.families.Gamma(link=sm.families.links.Log()), var_weights=positive.ClaimNb))
    rows = []
    for component, model, truth in [('frequency', fm, [np.log(.14), np.log(1.9), .034, .09]),
                                    ('severity_uncapped', gm, [np.log(3600*1.138), np.log(1.15)])]:
        for name, actual in zip(model.params.index, truth, strict=True):
            lower, upper = model.conf_int().loc[name]
            rows.append({'component': component, 'term': name, 'truth': actual,
                         'estimate': model.params[name], 'covered': lower <= actual <= upper})
    return rows


def replicate(n, index, reference, bootstrap=0):
    seed = 2_000_000 + 10*n + index
    raw, claims = synthetic_data(n, seed)
    joined, claims, _ = load_joined(raw, claims)
    train, test, d = prepare(joined, claims, seed=seed+2_000_000)
    refs, cap = d['references'], d['severity_cap_eur']
    e, loss, count = (test[c].to_numpy() for c in ('Exposure', 'ClaimAmount', 'ClaimNb'))
    truth, _ = oracle(test, cap)
    true_rate = .14*(1+.9*(test.DrivAge.to_numpy()<26))*np.exp(.17*(test.BonusMalus.to_numpy()-100)/50)*(test.Density.to_numpy()/100)**.09
    predictions = {}
    for name, fcols, scols in [('legacy', FREQ_STEPS[-1], SEV_STEPS[2]), ('selected', FREQUENCY, SEVERITY)]:
        fm = fit_component(train, refs, fcols, 'frequency')
        gm = fit_component(train, refs, scols, 'severity')
        _, meta = tariff_table(fm, gm, train, d)
        rate = np.asarray(fm.predict(test))
        mean = np.asarray(gm.predict(test))
        body, _ = premium_components(rate, mean, meta['calibration_body'], 0.)
        predictions['legacy' if name == 'legacy' else 'selected_flat'] = (rate, body+meta['tail_surcharge_eur'])
        if name == 'selected':
            m = train.ExcessAmount.sum()/train.ClaimNb.sum()
            ref = excess_mean(reference, cap)
            body, tail = premium_components(rate, mean, meta['calibration_body'], m)
            predictions['selected_per_claim'] = (rate, body+tail)
            _, credible_tail = premium_components(rate, mean, meta['calibration_body'], credibility(m, ref, train.ClaimNb.sum(), 2000))
            predictions['selected_credibility'] = (rate, body+credible_tail)
    predictions['null'] = (np.full(len(test), train.ClaimNb.sum()/train.Exposure.sum()),
                           np.full(len(test), train.ClaimAmount.sum()/train.Exposure.sum()))
    predictions['oracle'] = (true_rate, truth)
    rows = [{'n': n, 'seed': seed, 'method': method, **metrics(e, loss, count, rate, premium, truth)}
            for method, (rate, premium) in predictions.items()]
    coefficients = [{'n': n, 'seed': seed, **row} for row in recovery(train)]
    samples = []
    rng = np.random.default_rng(seed+4_000_000)
    for b in range(bootstrap):
        ix = rng.integers(0, len(test), len(test))
        for method, (rate, premium) in predictions.items():
            samples.append({'method': method, 'draw': b, **metrics(e[ix], loss[ix], count[ix], rate[ix], premium[ix], truth[ix])})
    return rows, coefficients, samples


def summarize(runs):
    rows = []
    for n, group in runs.groupby('n'):
        baseline = group.loc[group.method == 'legacy'].set_index('seed').relative_rmse
        for method, data in group.groupby('method'):
            delta = data.set_index('seed').relative_rmse - baseline
            half = t.ppf(.975, len(delta)-1)*delta.std()/np.sqrt(len(delta)) if len(delta)>1 else np.nan
            rows.append({'n': n, 'method': method, 'repetitions': len(data),
                         'median_rmse': data.relative_rmse.median(), 'mean_bias': data.relative_bias.mean(),
                         'mean_rmse_delta': delta.mean(), 'delta_lower95': delta.mean()-half,
                         'delta_upper95': delta.mean()+half, 'ae_p05': data.ae.quantile(.05),
                         'ae_median': data.ae.median(), 'ae_p95': data.ae.quantile(.95),
                         'gini_p05': data.gini.quantile(.05), 'gini_p95': data.gini.quantile(.95),
                         'mean_poisson_deviance': data.poisson_deviance.mean(),
                         'mean_tweedie_deviance': data.tweedie_deviance.mean()})
    return pd.DataFrame(rows)


def run(output, repetitions=REPETITIONS, sizes=SIZES, bootstrap=500):
    output = Path(output)
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError('Choose an empty output directory')
    if not 1 <= repetitions <= REPETITIONS or not sizes or not set(sizes).issubset(SIZES) or len(set(sizes)) != len(sizes) or bootstrap < 0:
        raise ValueError('Invalid study design')
    _, reference = synthetic_data(500_000, REFERENCE_SEED)
    reference = reference.ClaimAmount.to_numpy()
    rows, coefficients, samples = [], [], []
    for n in sizes:
        for index in range(repetitions):
            a, b, c = replicate(n, index, reference, bootstrap if n == 6500 and index == 0 else 0)
            rows.extend(a); coefficients.extend(b); samples.extend(c)
    runs, recovery_data = pd.DataFrame(rows), pd.DataFrame(coefficients)
    recovery_data['error'] = recovery_data.estimate-recovery_data.truth
    recovery_summary = recovery_data.groupby(['n', 'component', 'term']).agg(
        truth=('truth', 'first'), bias=('error', 'mean'), sd=('estimate', 'std'),
        rmse=('error', lambda x: np.sqrt(np.mean(x*x))), coverage=('covered', 'mean'),
        repetitions=('covered', 'size')).reset_index()
    summary = summarize(runs)
    output.mkdir(parents=True, exist_ok=True)
    for name, data in [('runs', runs), ('summary', summary), ('recovery', recovery_data), ('recovery_summary', recovery_summary)]:
        data.to_csv(output/f'{name}.csv', index=False)
    write_rmse_summaries(runs, output)
    if samples:
        draws = pd.DataFrame(samples)
        draws.to_csv(output/'bootstrap.csv', index=False)
        draws.drop(columns='draw').groupby('method').quantile([.025,.975]).to_csv(output/'bootstrap_intervals.csv')
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', default='results/confirmation')
    parser.add_argument('--repetitions', type=int, default=REPETITIONS)
    parser.add_argument('--sizes', nargs='+', type=int, default=list(SIZES))
    parser.add_argument('--bootstrap', type=int, default=500)
    args = parser.parse_args()
    print(run(args.output, args.repetitions, args.sizes, args.bootstrap).to_string(index=False))


if __name__ == '__main__':
    main()
