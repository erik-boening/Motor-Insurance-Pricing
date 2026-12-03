import numpy as np
import pytest
from openpyxl import load_workbook

from src.current_tariff import fit_tariff, predict, run
from src.load import load_joined
from src.prepare import prepare
from src.synthetic import synthetic_data


def test_current_tariff_balance_and_factors():
    raw, claims = synthetic_data(6500, 123)
    joined, claims, _ = load_joined(raw, claims)
    train, test, decisions = prepare(joined, claims, seed=123)
    frequency, severity, factors, meta = fit_tariff(train, decisions)
    rate, mean, body, tail = predict(frequency, severity, train, meta)
    assert np.dot(train.Exposure, body) == pytest.approx(train.CappedAmount.sum())
    assert np.dot(train.Exposure, tail) == pytest.approx(train.ExcessAmount.sum())
    assert np.dot(train.Exposure, rate) == pytest.approx(train.ClaimNb.sum())
    # Shared age indicators imply exact frequency and body balance per age band.
    assert meta['calibration_body'] == pytest.approx(1., rel=1e-10)
    for band in train.DrivAgeBand.cat.categories:
        mask = (train.DrivAgeBand == band).to_numpy()
        assert np.dot(train.Exposure.to_numpy()[mask], rate[mask]) == pytest.approx(train.ClaimNb.to_numpy()[mask].sum(), rel=1e-9)
        assert np.dot(train.Exposure.to_numpy()[mask], body[mask]) == pytest.approx(train.CappedAmount.to_numpy()[mask].sum(), rel=1e-9)
    np.testing.assert_allclose(tail/rate, meta['excess_per_claim'])
    lookup = factors.set_index(['merkmal', 'klasse'])
    rate, mean, body, tail = predict(frequency, severity, test, meta)
    for i, row in enumerate(test.itertuples()):
        age = lookup.loc[('DrivAgeBand', row.DrivAgeBand)]
        bm = lookup.loc[('BonusMalusStep', 'je +10 BonusMalus'), 'frequenz_faktor']
        density = lookup.loc[('logDensityCentered', 'bei Dichteverdopplung'), 'frequenz_faktor']
        f = meta['base_frequency']*age.frequenz_faktor*bm**row.BonusMalusStep*density**(row.logDensityCentered/np.log(2))
        s = meta['base_severity']*age.hoehe_faktor
        assert f == pytest.approx(rate[i], rel=1e-10)
        assert s == pytest.approx(mean[i], rel=1e-10)
        assert f*(meta['calibration_body']*s+meta['excess_per_claim']) == pytest.approx(body[i]+tail[i], rel=1e-10)


def test_reference_run_and_workbook(tmp_path):
    result = run(tmp_path)
    meta, test = result['tariff'], result['metrics']['test']
    # Frozen numeric reference, seed 123; cross-platform tolerance, not byte identity.
    for key, expected in {'base_frequency': .14341524419731871, 'base_severity': 3971.469672821827,
                          'calibration_body': 1., 'excess_per_claim': 626.4096382494906,
                          'cap': 13534.55039939976}.items():
        assert meta[key] == pytest.approx(expected, rel=1e-8, abs=1e-10)
    for key, expected in {'ae': .7540845597515755, 'poisson_deviance': .5452465865655477,
                          'tweedie_deviance': 148.04460978964624, 'relative_rmse': .14800935037244295,
                          'expected_body': 753543.9123545256, 'expected_tail': 122733.87171157605}.items():
        assert test[key] == pytest.approx(expected, rel=1e-8, abs=1e-10)
    wb = load_workbook(tmp_path/'SYNTHETIC_calculator.xlsx')
    ws = wb['Calculator']
    assert ws['B18'].value == '=B13*B16'
    assert ws['B19'].value == '=SUM(B17:B18)'
    assert ws['B20'].value == '=B7*B19'
    assert ws['B16'].value == pytest.approx(meta['excess_per_claim'])
    assert ws['B22'].value == pytest.approx(meta['cap'])
    assert ws['B4'].number_format == '@'
    assert 'AgeOptions' in wb.defined_names
