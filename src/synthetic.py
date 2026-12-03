"""Independent synthetic simulation. No empirical data or calibrated parameters."""
import numpy as np
import pandas as pd


def synthetic_data(n=6500, seed=123):
    rng=np.random.default_rng(seed)
    idpol=np.arange(100001,100001+n)
    age=rng.integers(18,80,n)
    vehage=rng.integers(0,21,n)
    power=rng.integers(4,12,n)
    bm=rng.integers(50,161,n)
    density=rng.integers(5,10000,n)
    exposure=rng.uniform(.3,1.,n)
    region=rng.choice(['R1','R2','R3'],n)
    brand=rng.choice(['B1','B2','B3'],n)
    gas=rng.choice(['Diesel','Regular'],n)
    freq=.14*(1+.9*(age<26)) * np.exp(.17*(bm-100)/50)*np.exp(.09*np.log(density/100))
    nb=rng.poisson(freq*exposure)
    freq_df=pd.DataFrame({'IDpol':idpol,'Exposure':exposure,'ClaimNb':nb,
           'DrivAge':age,'VehAge':vehage,'VehPower':power,'BonusMalus':bm,
           'VehBrand':brand,'VehGas':gas,'Region':region,
           'Density':density,'Area':np.where(density<700,'A','F')})
    rows=[]
    for i in np.flatnonzero(nb>0):
        for j in range(int(nb[i])):
            value=rng.gamma(2,1800)*(1+.15*(age[i]<26))
            if rng.random()<.002: value*=70
            rows.append((int(idpol[i]),float(value)))
    sev_df=pd.DataFrame(rows,columns=['IDpol','ClaimAmount'])
    return freq_df,sev_df


def oracle(frame, cap):
    """True annual total and excess means for the original simulator."""
    young = frame.DrivAge.to_numpy() < 26
    rate = .14 * (1 + .9 * young) * np.exp(.17 * (frame.BonusMalus.to_numpy() - 100) / 50)
    rate *= (frame.Density.to_numpy() / 100) ** .09
    theta = 1800 * (1 + .15 * young)
    excess = .998 * (cap + 2 * theta) * np.exp(-cap / theta)
    excess += .002 * (cap + 140 * theta) * np.exp(-cap / (70 * theta))
    return rate * 2 * theta * (1 + .002 * 69), rate * excess
