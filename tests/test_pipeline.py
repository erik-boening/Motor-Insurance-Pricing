import numpy as np
from src.synthetic import synthetic_data
from src.load import load_joined
from src.prepare import prepare
from src.models import model_frequency,model_severity,tariff_table,predict_premium


def test_reconciliation():
    f,s=synthetic_data(n=600,seed=3)
    f.loc[0,'ClaimNb']+=1  # deliberately inconsistent, should be detected
    df,claims,audit=load_joined(f,s)
    assert audit['mismatch_policy_count']>=1
    assert df.ClaimNb.sum()==len(claims)
    assert abs(df.ClaimAmount.sum()-claims.ClaimAmount.sum())<1e-6


def test_technique_and_calibration():
    f,s=synthetic_data(n=2000,seed=22)
    df,claims,audit=load_joined(f,s)
    train,test,d=prepare(df,claims, min_region_exposure=40,min_brand_exposure=40)
    assert len(set(train.IDpol)&set(test.IDpol))==0
    assert 0<d['severity_cap_eur']
    ffit,_=model_frequency(train,d['references'])
    sfit,_=model_severity(train,d['references'])
    t,meta=tariff_table(ffit,sfit,train,d)
    assert np.isclose((ffit.predict(train)*train.Exposure).sum(),train.ClaimNb.sum(),rtol=1e-6)
    pred=predict_premium(ffit,sfit,train,meta)
    assert np.isclose((pred*train.Exposure).sum(),train.ClaimAmount.sum(),rtol=1e-6)
    assert (predict_premium(ffit,sfit,test,meta)>0).all()
    assert (t.loc[t.merkmal=='Basis','kombinierter_faktor']>0).all()


def test_hand_calculation_against_glm():
    from src.prepare import CATEGORICAL
    f,s=synthetic_data(n=2500,seed=77)
    combined,claims,_=load_joined(f,s)
    train,test,d=prepare(combined,claims,min_region_exposure=40,min_brand_exposure=40)
    fm,_=model_frequency(train,d['references'])
    sm,_=model_severity(train,d['references'])
    tariff,meta=tariff_table(fm,sm,train,d)
    factor={(str(r.merkmal),str(r.klasse)):float(r.kombinierter_faktor)
            for r in tariff.itertuples()}
    baseline=meta['base_body_eur']; tail=meta['tail_surcharge_eur']
    actual=predict_premium(fm,sm,test.iloc[:80],meta)
    manual=[]
    for row in test.iloc[:80].itertuples():
        body=baseline
        for c in CATEGORICAL:
            body*=factor[(c,str(getattr(row,c)))]
        body*=factor[('BonusMalusStep','je +10 BonusMalus')]**row.BonusMalusStep
        body*=factor[('logDensityCentered','bei Dichteverdopplung')]**(row.logDensityCentered/np.log(2))
        manual.append(body+tail)
    np.testing.assert_allclose(manual,actual,rtol=5e-8)
