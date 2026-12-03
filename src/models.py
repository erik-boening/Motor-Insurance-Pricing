"""GLM fitting and tariff factors."""
import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy.stats import chi2
from scipy.optimize import linprog
from .prepare import CATEGORICAL


def term(col, refs):
    if col in CATEGORICAL:
        return f'C({col}, Treatment(reference={refs[col]!r}))'
    return col


def formula(target, columns, refs):
    return target+' ~ '+ (' + '.join(term(c,refs) for c in columns) if columns else '1')

FREQ_STEPS = [[],['DrivAgeBand'],['DrivAgeBand','BonusMalusStep'],
    ['DrivAgeBand','BonusMalusStep','VehAgeBand','VehPowerBand'],
    ['DrivAgeBand','BonusMalusStep','VehAgeBand','VehPowerBand','VehGas','logDensityCentered'],
    ['DrivAgeBand','BonusMalusStep','VehAgeBand','VehPowerBand','VehGas','logDensityCentered','RegionGroup'],
    ['DrivAgeBand','BonusMalusStep','VehAgeBand','VehPowerBand','VehGas','logDensityCentered','RegionGroup','VehBrandGroup']]
SEV_STEPS=[[],['DrivAgeBand'],['DrivAgeBand','BonusMalusStep'],
           ['DrivAgeBand','BonusMalusStep','VehBrandGroup']]


def check_poisson_separation(model):
    """Detect recession directions of the Poisson log-likelihood."""
    if not isinstance(model.family, sm.families.Poisson):
        return
    positive = model.exog[model.endog > 0]
    zero = model.exog[model.endog == 0]
    p = model.exog.shape[1]
    if len(positive) and np.linalg.matrix_rank(positive) == p:
        return
    if not len(zero):
        return
    # X_pos d=0, X_zero d<=0, at least one strict inequality.
    # Normalize the sum of zero-row projections to -1 by homogeneity.
    result = linprog(np.zeros(p), A_ub=zero, b_ub=np.zeros(len(zero)),
                     A_eq=np.vstack([positive, zero.sum(axis=0)]),
                     b_eq=np.r_[np.zeros(len(positive)), -1.],
                     bounds=[(None, None)]*p, method='highs')
    if result.success:
        raise ValueError('Poisson separation: no finite maximum likelihood estimate')
    if result.status != 2:
        raise ValueError('Poisson separation check inconclusive')


def fit_glm(model):
    """Reject unidentified or unconverged fits instead of exporting a tariff."""
    if np.linalg.matrix_rank(model.exog) != model.exog.shape[1]:
        raise ValueError('GLM design matrix is rank deficient')
    check_poisson_separation(model)
    fit = model.fit(maxiter=70)
    if not fit.converged or not np.isfinite(fit.params).all():
        raise ValueError('GLM did not converge to finite coefficients')
    return fit


FREQUENCY = ('DrivAgeBand', 'BonusMalusStep', 'logDensityCentered')
SEVERITY = ('DrivAgeBand',)


def fit_component(frame, refs, columns, component):
    if component == 'frequency':
        model = smf.glm(formula('ClaimNb', columns, refs), data=frame,
                        family=sm.families.Poisson(), offset=np.log(frame.Exposure))
    elif component == 'severity':
        positive = frame.loc[frame.ClaimNb > 0]
        model = smf.glm(formula('AvgClaimCapped', columns, refs), data=positive,
                        family=sm.families.Gamma(link=sm.families.links.Log()),
                        var_weights=positive.ClaimNb)
    else:
        raise ValueError('Unknown component')
    return fit_glm(model)


def model_frequency(train, refs):
    result=[]; previous=None; fit=None
    for cols in FREQ_STEPS:
        f=formula('ClaimNb',cols,refs)
        fit=fit_glm(smf.glm(f,data=train,family=sm.families.Poisson(),
                    offset=np.log(train['Exposure'].to_numpy())))
        row={'step':len(cols),'variables':'+'.join(cols) or 'Null',
             'aic':float(fit.aic),'deviance':float(fit.deviance),
             'pearson_dispersion':float(fit.pearson_chi2/fit.df_resid),
             'df_model':int(fit.df_model)}
        if previous is not None:
            diff=max(0,2*(fit.llf-previous.llf))
            row['lrt_chisq']=float(diff)
            row['lrt_df']=int(fit.df_model-previous.df_model)
            row['lrt_p']=float(chi2.sf(diff,row['lrt_df'])) if row['lrt_df']>0 else np.nan
        result.append(row); previous=fit
    return fit,pd.DataFrame(result)


def model_severity(train, refs, selected_step=None):
    sev=train.loc[(train['ClaimNb']>0)&(train['AvgClaimCapped']>0)].copy()
    result=[]; fit=None; previous=None; candidate_fits=[]
    if selected_step is not None and selected_step not in range(len(SEV_STEPS)):
        raise ValueError(f"selected_step must be in 0..{len(SEV_STEPS)-1}")
    for cols in SEV_STEPS:
        fit=fit_glm(smf.glm(formula('AvgClaimCapped',cols,refs),data=sev,
                    family=sm.families.Gamma(link=sm.families.links.Log()),
                    var_weights=sev['ClaimNb']))
        row={'step':len(cols),'variables':'+'.join(cols) or 'Null',
             'aic':float(fit.aic),'deviance':float(fit.deviance),
             'pearson_dispersion':float(fit.pearson_chi2/fit.df_resid),
             'df_model':int(fit.df_model)}
        if previous is not None:
            # Gamma dispersion is estimated; AIC is the preferred descriptive comparison.
            row['deviance_drop']=float(previous.deviance-fit.deviance)
        result.append(row); previous=fit; candidate_fits.append(fit)
    # Historical tariff defaults to the full severity specification.
    chosen = (len(SEV_STEPS)-1) if selected_step is None else selected_step
    table=pd.DataFrame(result)
    table['selected_for_tariff'] = table.index == chosen
    return candidate_fits[chosen],table


def predict_annual(model, df):
    return np.asarray(model.predict(df),dtype=float)


def coefficient_export(model, component):
    ci=model.conf_int()
    return pd.DataFrame({'component':component,'term':model.params.index,
        'beta':model.params.to_numpy(), 'factor':np.exp(model.params.to_numpy()),
        'lower95':np.exp(ci.iloc[:,0].to_numpy()),
        'upper95':np.exp(ci.iloc[:,1].to_numpy()),
        'p_value':model.pvalues.to_numpy()})


def get_coefficient(model, col, klass=None, reference=None):
    if klass is None:
        if col not in ('BonusMalusStep', 'logDensityCentered'):
            raise KeyError(col)
        return float(model.params.get(col, 0.))
    if col not in CATEGORICAL:
        raise KeyError(col)
    prefix = f'C({col}, Treatment(reference='
    infos = [info for factor, info in model.model.data.design_info.factor_infos.items()
             if factor.name().startswith(prefix)]
    if not infos:
        return 0.  # Feature not in this model.
    if klass not in infos[0].categories:
        raise KeyError(f'{col}: {klass}')
    if klass == reference:
        return 0.
    name = f'C({col}, Treatment(reference={reference!r}))[T.{klass}]'
    return float(model.params[name])


def tariff_table(freq_fit,sev_fit,train,decisions):
    refs=decisions['references']
    base_freq=float(np.exp(freq_fit.params['Intercept']))
    base_sev=float(np.exp(sev_fit.params['Intercept']))
    rate_body= predict_annual(freq_fit,train) * predict_annual(sev_fit,train)
    projected=float(np.sum(train['Exposure'].to_numpy()*rate_body))
    actual=float(train['CappedAmount'].sum())
    calibration=actual/projected
    tail=float(train['ExcessAmount'].sum()/train['Exposure'].sum())
    rows=[{'merkmal':'Basis','klasse':'Referenzprofil','referenz':'',
           'frequenz_faktor':base_freq,'hoehe_faktor':base_sev,
           'kombinierter_faktor':base_freq*base_sev*calibration,
           'hinweis':'Euro/Jahr (Basis nach Body-Kalibrierung); Zuschlag separat'}]
    for c in CATEGORICAL:
        levels=list(train[c].cat.categories)
        for val in levels:
            a=np.exp(get_coefficient(freq_fit,c,str(val),refs[c]))
            b=np.exp(get_coefficient(sev_fit,c,str(val),refs[c]))
            rows.append({'merkmal':c,'klasse':str(val),'referenz':refs[c],
                         'frequenz_faktor':float(a),'hoehe_faktor':float(b),
                         'kombinierter_faktor':float(a*b),
                         'hinweis':'Referenz' if str(val)==refs[c] else ''})
    for c,cl,hint,mul in [
        ('BonusMalusStep','je +10 BonusMalus','Exponent (BonusMalus-100)/10',1),
        ('logDensityCentered','bei Dichteverdopplung','Exponent log(Density/100)/log(2)',np.log(2))]:
        a=np.exp(get_coefficient(freq_fit,c)*mul);b=np.exp(get_coefficient(sev_fit,c)*mul)
        rows.append({'merkmal':c,'klasse':cl,'referenz':'100' if c=='BonusMalusStep' else '100 Einw./km²',
                     'frequenz_faktor':float(a),'hoehe_faktor':float(b),
                     'kombinierter_faktor':float(a*b),'hinweis':hint})
    rows.append({'merkmal':'Großschaden','klasse':'pauschaler Zuschlag (EUR/Jahr)',
                 'referenz':'alle Verträge','frequenz_faktor':np.nan,
                 'hoehe_faktor':np.nan,'kombinierter_faktor':tail,
                 'hinweis':'additiv, nicht multiplikativ'})
    meta={'base_frequency':base_freq,'base_severity':base_sev,
          'base_body_eur':base_freq*base_sev*calibration,
          'calibration_body':calibration,'tail_surcharge_eur':tail,
          'base_total_eur':base_freq*base_sev*calibration+tail,
          'observed_train_claims_eur':float(train['ClaimAmount'].sum()),
          'estimated_train_claims_eur':float(actual+train['Exposure'].sum()*tail),
          'references':refs,
          'tariff_formula':'body_rate=base_body*categorical_factors*BM_factor^((BMcap-100)/10)*DensityDoubleFactor^(log(Density/100)/log(2)); annual_premium=body_rate+tail_surcharge'}
    return pd.DataFrame(rows),meta


def predict_premium(freq_fit,sev_fit,df,meta):
    body=predict_annual(freq_fit,df)*predict_annual(sev_fit,df)*meta['calibration_body']
    return body+meta['tail_surcharge_eur']


def premium_components(rate, mean, calibration, excess_per_claim):
    """Annual capped and excess components, for a common excess per claim."""
    return rate * mean * calibration, rate * excess_per_claim
