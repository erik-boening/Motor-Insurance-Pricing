"""Validate and reconcile simulated policies and positive individual claims."""
import numpy as np
import pandas as pd


def load_joined(freq: pd.DataFrame, sev: pd.DataFrame):
    freq, sev = freq.copy(), sev.copy()
    numeric = ['ClaimNb', 'Exposure', 'DrivAge', 'VehAge', 'VehPower', 'BonusMalus', 'Density']
    categories = ['VehBrand', 'VehGas', 'Region']
    for frame, required in ((freq, {'IDpol', *numeric, *categories}),
                            (sev, {'IDpol', 'ClaimAmount'})):
        missing = required - set(frame.columns)
        if missing:
            raise ValueError(f'Missing columns: {sorted(missing)}')
        ids = pd.to_numeric(frame.IDpol, errors='raise')
        if not np.isfinite(ids).all() or not (ids % 1 == 0).all():
            raise ValueError('Policy IDs must be finite integers')
        frame['IDpol'] = ids.astype('int64')
    if freq.IDpol.duplicated().any():
        raise ValueError('Policy IDs must be unique')
    for col in numeric:
        freq[col] = pd.to_numeric(freq[col], errors='raise')
    if not np.isfinite(freq[numeric].to_numpy()).all():
        raise ValueError('Policy numeric fields must be finite')
    if (freq.Exposure.le(0) | freq.Exposure.gt(1) | freq.DrivAge.lt(18) |
        freq.VehAge.lt(0) | freq.VehPower.le(0) | freq.Density.le(0) |
        freq.ClaimNb.lt(0) | freq.ClaimNb.mod(1).ne(0)).any():
        raise ValueError('Invalid policy values')
    for col in categories:
        if freq[col].isna().any() or freq[col].astype(str).str.strip().eq('').any():
            raise ValueError(f'Missing category: {col}')
        freq[col] = freq[col].astype(str)
    sev['ClaimAmount'] = pd.to_numeric(sev.ClaimAmount, errors='raise')
    if not np.isfinite(sev.ClaimAmount).all() or sev.ClaimAmount.le(0).any():
        raise ValueError('Claim amounts must be finite and positive')
    if not sev.IDpol.isin(freq.IDpol).all():
        raise ValueError('Claim without matching policy')
    grouped = sev.groupby('IDpol').ClaimAmount.agg(ClaimNbLinked='size', ClaimAmount='sum')
    merged = freq.rename(columns={'ClaimNb': 'ClaimNbReported'}).merge(
        grouped, left_on='IDpol', right_index=True, how='left', validate='one_to_one')
    merged['ClaimNbLinked'] = merged.ClaimNbLinked.fillna(0).astype('int64')
    merged['ClaimAmount'] = merged.ClaimAmount.fillna(0.)
    merged['ClaimNb'] = merged.ClaimNbLinked
    audit = {'rows_frequency': len(freq), 'rows_severity': len(sev),
             'mismatch_policy_count': int(merged.ClaimNbReported.ne(merged.ClaimNbLinked).sum())}
    return merged, sev, audit
