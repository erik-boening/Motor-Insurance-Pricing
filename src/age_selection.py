"""Exploratory comparison of original CV and parsimonious age selection."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from sklearn.metrics import mean_gamma_deviance, mean_poisson_deviance
from sklearn.model_selection import KFold
from statsmodels.tools.sm_exceptions import PerfectSeparationError

from .load import load_joined
from .models import FREQUENCY, SEVERITY, FREQ_STEPS, SEV_STEPS, fit_glm, premium_components
from .prepare import CATEGORICAL, NUMERIC, add_fold_claim_targets, fold_preprocessing, prepare
from .selection import CANDIDATES
from .synthetic import synthetic_data, oracle

CUTS = (20, 25, 30, 40, 50, 60, 70)
SIZES = (6500, 25000)
# Candidate is (features, age cut); None retains the original coding.
ORIGINAL = tuple((columns, None) for columns in CANDIDATES)
BASELINES = ((tuple(FREQ_STEPS[-1]), None), (tuple(SEV_STEPS[2]), None))
FIXED = ((FREQUENCY, None), (SEVERITY, None))


def candidates(component):
    core = FREQUENCY if component == 'frequency' else SEVERITY
    return ORIGINAL + tuple((core, cut) for cut in CUTS)


def design_blocks(frame):
    blocks = {col: pd.get_dummies(frame[col], drop_first=True, dtype=float).to_numpy()
              for col in CATEGORICAL}
    blocks.update({col: frame[[col]].to_numpy(dtype=float) for col in NUMERIC})
    blocks.update({cut: (frame.DrivAge.to_numpy() > cut).astype(float)[:, None] for cut in CUTS})
    blocks['intercept'] = np.ones((len(frame), 1))
    return blocks


def matrix(blocks, candidate):
    columns, cut = candidate
    return np.column_stack([blocks['intercept']] + [blocks[cut if col == 'DrivAgeBand' and cut is not None else col]
                                                   for col in columns])


def fit(frame, x, component):
    if component == 'frequency':
        return fit_glm(sm.GLM(frame.ClaimNb.to_numpy(), x, family=sm.families.Poisson(),
                              offset=np.log(frame.Exposure.to_numpy())))
    positive = frame.ClaimNb.to_numpy() > 0
    return fit_glm(sm.GLM(frame.AvgClaimCapped.to_numpy()[positive], x[positive],
                          family=sm.families.Gamma(link=sm.families.links.Log()),
                          var_weights=frame.ClaimNb.to_numpy()[positive]))


def score(frame, x, model, component):
    pred = model.predict(x)
    if component == 'frequency':
        return mean_poisson_deviance(frame.ClaimNb, pred * frame.Exposure), len(frame)
    positive = frame.ClaimNb.to_numpy() > 0
    weight = frame.ClaimNb.to_numpy()[positive]
    return mean_gamma_deviance(frame.AvgClaimCapped.to_numpy()[positive], pred[positive], sample_weight=weight), weight.sum()


def choose(scores, weights, parameters, one_se):
    """Choose smallest model within one paired fold-SE of the best pooled score."""
    pooled = {c: float(np.average(v, weights=weights)) for c, v in scores.items()}
    best = min(pooled, key=lambda c: (pooled[c], parameters[c], repr(c)))
    if not one_se:
        return best
    eligible = []
    for c, v in scores.items():
        delta = np.asarray(v) - scores[best]
        mean = np.average(delta, weights=weights)
        # Ratio-estimator linearization; heuristic since training folds overlap.
        centered = len(weights) * weights / weights.sum() * (delta - mean)
        se = centered.std(ddof=1) / np.sqrt(len(weights))
        if mean <= se + 1e-14:
            eligible.append(c)
    return min(eligible, key=lambda c: (parameters[c], pooled[c], repr(c)))


def select(train, claims, seed, *, comparison=True):
    train = train.sort_values('IDpol').reset_index(drop=True)
    claims = claims.loc[claims.IDpol.isin(train.IDpol)]
    folds = []
    for i, j in KFold(5, shuffle=True, random_state=seed).split(train):
        f, v, _, _ = fold_preprocessing(train.iloc[i], train.iloc[j])
        f, v, _ = add_fold_claim_targets(f, v, claims)
        folds.append((f, v, design_blocks(f), design_blocks(v)))
    full = design_blocks(train)
    winners = {name: [] for name in (('legacy', 'fixed', 'cv_min', 'cv_1se', 'cv_merged') if comparison else ('cv_merged',))}
    rejected = {}
    for index, component in enumerate(('frequency', 'severity')):
        scores, models, parameters = {}, {}, {}
        rejected[component] = []
        for candidate in candidates(component):
            try:
                fold_scores = []
                for f, v, xf, xv in folds:
                    model = fit(f, matrix(xf, candidate), component)
                    loss, _ = score(v, matrix(xv, candidate), model, component)
                    fold_scores.append(loss)
                if not np.isfinite(fold_scores).all():
                    raise ValueError('Nonfinite validation score')
                model = fit(train, matrix(full, candidate), component)
                models[candidate] = model
                scores[candidate] = np.asarray(fold_scores)
                parameters[candidate] = len(model.params)
            except (ValueError, np.linalg.LinAlgError, PerfectSeparationError) as exc:
                rejected[component].append(f'{candidate!r}: {exc}')
        if not scores:
            raise ValueError('No valid candidate')
        weights = np.asarray([len(v) if component == 'frequency' else v.ClaimNb.sum() for _, v, _, _ in folds])
        old = {c: v for c, v in scores.items() if c in ORIGINAL}
        choices = {'cv_merged': choose(scores, weights, parameters, True)}
        if comparison:
            choices.update(legacy=BASELINES[index], fixed=FIXED[index],
                           cv_min=choose(old, weights, parameters, False),
                           cv_1se=choose(old, weights, parameters, True))
        for name, candidate in choices.items():
            model = models.get(candidate)
            if model is None:  # baselines need only a valid full TRAIN fit
                model = fit(train, matrix(full, candidate), component)
            winners[name].append((candidate, model))
    return winners, rejected


def replicate(n, seed, split_seed=None):
    raw, claims = synthetic_data(n, seed)
    joined, claims, _ = load_joined(raw, claims)
    train, test, d = prepare(joined, claims, seed=seed+1_000_000 if split_seed is None else split_seed)
    winners, rejected = select(train, claims, seed)
    xtrain, xtest = design_blocks(train), design_blocks(test)
    truth, _ = oracle(test, d['severity_cap_eur'])
    rows = []
    for method, ((fc, fm), (sc, smodel)) in winners.items():
        ftrain, strain = fm.predict(matrix(xtrain, fc)), smodel.predict(matrix(xtrain, sc))
        rate, mean = fm.predict(matrix(xtest, fc)), smodel.predict(matrix(xtest, sc))
        c = train.CappedAmount.sum() / np.dot(train.Exposure, ftrain*strain)
        m = train.ExcessAmount.sum()/train.ClaimNb.sum()
        body, tail = premium_components(rate, mean, c, m)
        if method == 'legacy':
            tail = train.ExcessAmount.sum()/train.Exposure.sum()
        premium = body + tail
        rows.append(dict(n=n, seed=seed, method=method, frequency=repr(fc), severity=repr(sc),
                         frequency_cut=fc[1], severity_cut=sc[1], parameters=len(fm.params)+len(smodel.params),
                         rejected_frequency=len(rejected['frequency']), rejected_severity=len(rejected['severity']),
                         relative_rmse=np.sqrt(np.average((premium/truth-1)**2, weights=test.Exposure)),
                         ae=test.ClaimAmount.sum()/np.dot(test.Exposure, premium)))
    return rows


def run(output, n, repetitions):
    output = Path(output)
    if output.exists() or n not in SIZES or not 1 <= repetitions <= 300:
        raise ValueError('Choose a new output file and valid study size')
    rows = []
    for j in range(repetitions):
        rows.extend(replicate(n, 5_000_000+10*n+j))
    pd.DataFrame(rows).to_csv(output, index=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    parser.add_argument('--n', type=int, choices=SIZES, default=6500)
    parser.add_argument('--repetitions', type=int, default=30)
    args = parser.parse_args()
    run(args.output, args.n, args.repetitions)
