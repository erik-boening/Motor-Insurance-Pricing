"""Hold-out calibration, equal-exposure lift, Lorenz and Gini."""
import numpy as np
import pandas as pd
from sklearn.metrics import mean_poisson_deviance, mean_gamma_deviance, mean_tweedie_deviance


def equal_exposure_groups(df, predicted, groups=10):
    v=df[['IDpol','Exposure','ClaimNb','ClaimAmount']].copy()
    v['predicted']=np.asarray(predicted)
    v=v.sort_values('predicted',kind='stable')
    cumulative=v['Exposure'].cumsum()
    v['dezil']=np.minimum((cumulative / v['Exposure'].sum()*groups).astype(int)+1,groups)
    v.loc[cumulative<=v['Exposure'].sum()/groups,'dezil']=1
    g=v.groupby('dezil',observed=True).agg(
      risk_years=('Exposure','sum'), observed_claims=('ClaimNb','sum'),
      observed_loss=('ClaimAmount','sum'))
    v['exp_claims']=v['predicted']*v['Exposure']
    g['predicted_claims']=v.groupby('dezil')['exp_claims'].sum()
    g['observed_frequency']=g['observed_claims']/g['risk_years']
    g['predicted_frequency']=g['predicted_claims']/g['risk_years']
    return g.reset_index()


def lorenz(df, predicted_annual, target='ClaimAmount'):
    v=pd.DataFrame({'exposure':df['Exposure'].to_numpy(),
      'observed':df[target].to_numpy(), 'pred':np.asarray(predicted_annual)})
    v=v.sort_values('pred',kind='stable')
    x=np.r_[0,v['exposure'].cumsum().to_numpy()/v['exposure'].sum()]
    total=v['observed'].sum()
    y=np.r_[0,v['observed'].cumsum().to_numpy()/total] if total>0 else np.zeros_like(x)
    gini=float(1-2*np.trapezoid(y,x)) if total>0 else np.nan
    index=np.unique(np.r_[0,np.linspace(0,len(x)-1,151).astype(int),len(x)-1])
    return pd.DataFrame({'exposure_share':x[index], 'claims_share':y[index]}),gini


def evaluate(train,test,freq,sev,premium,baseline_freq):
    results={}
    for name,frame in [('train',train),('test',test)]:
        rate=freq.predict(frame)
        expected_count=rate*frame['Exposure'].to_numpy()
        expected_amount=premium(frame)*frame['Exposure'].to_numpy()
        sev_frame=frame.loc[(frame['ClaimNb']>0)&(frame['AvgClaimCapped']>0)]
        s_pred=sev.predict(sev_frame)
        results[name]={
          'policies':int(len(frame)), 'exposure':float(frame.Exposure.sum()),
          'observed_count':int(frame.ClaimNb.sum()),
          'expected_count':float(expected_count.sum()),
          'observed_claim_eur':float(frame.ClaimAmount.sum()),
          'expected_claim_eur':float(expected_amount.sum()),
          'actual_expected_frequency':float(frame.ClaimNb.sum()/max(expected_count.sum(),1e-9)),
          'actual_expected_premium':float(frame.ClaimAmount.sum()/max(expected_amount.sum(),1e-9)),
          'poisson_deviance':float(mean_poisson_deviance(frame.ClaimNb,expected_count)),
          'poisson_null_deviance':float(mean_poisson_deviance(
               frame.ClaimNb,baseline_freq*frame.Exposure.to_numpy())),
          'gamma_deviance':float(mean_gamma_deviance(
               sev_frame['AvgClaimCapped'],s_pred,sample_weight=sev_frame.ClaimNb)),
          'mean_observed_pure_premium_eur':float(frame.ClaimAmount.sum()/frame.Exposure.sum()),
          'mean_predicted_pure_premium_eur':float(expected_amount.sum()/frame.Exposure.sum())}
    rate_test=freq.predict(test)
    pure_test=premium(test)
    deciles=equal_exposure_groups(test,rate_test)
    lorenz_count,gini_count=lorenz(test,rate_test,target='ClaimNb')
    lorenz_loss,gini_loss=lorenz(test,pure_test,target='ClaimAmount')
    results['test']['gini_frequency']=gini_count
    results['test']['gini_pure_premium']=gini_loss
    return results,deciles,lorenz_count,lorenz_loss


def concentration(e, loss, prediction):
    groups = pd.DataFrame({'e': e, 'y': loss, 'p': prediction}).groupby('p', sort=True).sum()
    if groups.y.sum() == 0:
        return np.nan
    x = np.r_[0, groups.e.cumsum()/groups.e.sum()]
    y = np.r_[0, groups.y.cumsum()/groups.y.sum()]
    return float(1-2*np.trapezoid(y, x))


def metrics(e, loss, count, rate, premium, truth):
    return {'relative_rmse': np.sqrt(np.average((premium/truth-1)**2, weights=e)),
            'relative_bias': np.average(premium/truth-1, weights=e),
            'ae': loss.sum()/np.dot(e, premium),
            'gini': concentration(e, loss, premium),
            'poisson_deviance': mean_poisson_deviance(count, e*rate),
            'tweedie_deviance': mean_tweedie_deviance(loss/e, premium, power=1.5, sample_weight=e)}
