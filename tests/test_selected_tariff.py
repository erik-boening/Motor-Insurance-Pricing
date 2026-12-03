import json
from copy import copy
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pytest
from openpyxl import load_workbook

from src.selected_tariff import factor_table, predict_factors, run
from src.tariff_workbook import export_tariff_workbook


def test_selected_export(tmp_path):
    result = run(tmp_path)
    meta = result['tariff']

    assert (meta['frequency_cut'], meta['severity_cut'], meta['parameters']) == (25, 30, 6)
    assert meta['calibration_body'] == pytest.approx(1.0005470775096659, rel=1e-8)
    assert result['metrics']['train']['ae'] == pytest.approx(1., rel=1e-10)
    assert result['metrics']['test']['relative_rmse'] == pytest.approx(.11496691129418699, rel=1e-8)
    assert result['metrics']['test']['ae'] == pytest.approx(.7564976587431003, rel=1e-8)
    tariff = pd.read_csv(tmp_path/'SYNTHETIC_tariff.csv')
    assert tariff.loc[tariff.feature=='DrivAge','level'].astype(int).tolist() == [18,26,31]

    book = load_workbook(tmp_path/'SYNTHETIC_calculator.xlsx')

    assert book.sheetnames == ['Tarifrechner', 'Tarifvergleich', 'Tariffaktoren', 'Erlaeuterungen', 'Rechenweg']
    sheet = book['Rechenweg']

    assert book['Tarifrechner']['E7'].value == '=Rechenweg!X6'
    assert sheet['X6'].value == '=IF(J6="OK",V6+W6,"")'
    assert sheet['Y6'].value == '=IF(J6="OK",X6*E6,"")'
    assert sheet['T6'].value == '=IF(J6="OK",Tariffaktoren!$B$5*PRODUCT(N6:P6),"")'
    assert sheet['J6'].value == '=IF(AND(F6:I6),"OK","Ungültig")'
    assert book['Tariffaktoren']['B5'].value == pytest.approx(meta['base_frequency'])
    assert book['Tariffaktoren']['B7'].value == pytest.approx(meta['calibration_body'])
    assert book['Tariffaktoren']['B11'].value == 25
    assert book['Tariffaktoren']['B12'].value == 30
    assert len(book['Tarifvergleich']._charts) == 2
    # Currency belongs either in the number format or in the adjacent unit/header, not both.
    for address in ('E7', 'E10'):
        assert '€' in book['Tarifrechner'][address].number_format

    for name, ranges in {
        'Tarifrechner': ('F15:F17',),
        'Tarifvergleich': ('H7:L16', 'D41:E102'),
        'Tariffaktoren': ('B6:B6', 'B8:B9'),
    }.items():
        for area in ranges:
            for cells in book[name][area]:
                for cell in cells:
                    assert '€' not in cell.number_format
                    assert 'EUR' not in cell.number_format

    assert '855,59' in book['Erlaeuterungen']['B6'].value
    assert book.calculation.fullCalcOnLoad
    assert book['Tariffaktoren']['A41'].value == 'https://github.com/erik-boening/Motor-Insurance-Pricing'
    assert book['Erlaeuterungen']['A35'].value == 'https://github.com/erik-boening/Motor-Insurance-Pricing'
    assert book['Erlaeuterungen']['A33'].value == (
        'Quelle: synthetischer Tarif, Seed 123. Modellwahrheit: src/synthetic.py; '
        'Koeffizienten aus dem Tarifexport.'
    )

    book.close()
    reference = Path(__file__).resolve().parents[1] / 'tariff'
    assert {p.name for p in tmp_path.iterdir()} == {p.name for p in reference.iterdir()} - {'SYNTHETIC_calculator_preview.png'}
    assert (reference/'SYNTHETIC_calculator_preview.png').is_file()

    for name in ('tariff', 'coefficients', 'lift', 'oracle_profiles'):
        filename = f'SYNTHETIC_{name}.csv'
        pd.testing.assert_frame_equal(pd.read_csv(tmp_path/filename), pd.read_csv(reference/filename),
                                      check_dtype=False, check_exact=False, rtol=1e-8, atol=1e-10)
        
    filename = 'SYNTHETIC_metrics.json'
    pd.testing.assert_frame_equal(
        pd.json_normalize(result), pd.json_normalize(json.loads((reference/filename).read_text(encoding='utf-8'))),
        check_dtype=False, check_exact=False, rtol=1e-8, atol=1e-10)

    filename = 'SYNTHETIC_lift.svg'
    assert (tmp_path/filename).read_text(encoding='utf-8') == (reference/filename).read_text(encoding='utf-8')
    filename = 'SYNTHETIC_calculator.xlsx'
    actual, expected = [load_workbook(p/filename) for p in (tmp_path, reference)]

    try:
        assert actual.sheetnames == expected.sheetnames
        regenerated_notes = {
            'Tariffaktoren': set(),
            'Erlaeuterungen': {'B6', 'B20', 'B24', 'A30', 'A33'},
        }
        for name in actual.sheetnames:
            assert actual[name].max_row == expected[name].max_row
            assert actual[name].max_column == expected[name].max_column
            for row in expected[name].iter_rows():
                for cell in row:
                    other = actual[name][cell.coordinate]
                    assert other.number_format == cell.number_format
                    assert copy(other.alignment) == copy(cell.alignment)
                    assert copy(other.font) == copy(cell.font)
                    if cell.coordinate in regenerated_notes.get(name, set()):
                        continue
                    value = other.value
                    if isinstance(cell.value, (int, float)):
                        assert value == pytest.approx(cell.value, rel=1e-8, abs=1e-10)
                    else:
                        assert value == cell.value
    finally:
        actual.close()
        expected.close()


def test_generic_selected_features(tmp_path):
    f = {'columns':['DrivAgeBand','RegionGroup'], 'cut':25, 'factors':{'DrivAgeBand':{'cut':25,'above':.5},'RegionGroup':{'R1':1.,'R2':2.}}}
    s = {'columns':['DrivAgeBand','BonusMalusStep'], 'cut':30, 'factors':{'DrivAgeBand':{'cut':30,'above':.8},'BonusMalusStep':1.1}}
    tariff = factor_table(f,s)
    meta = {'base_frequency':.3,'base_severity':4000.,'calibration_body':1.,'excess_per_claim':500.,'frequency_cut':25,'severity_cut':30,'cap':10000.,'quantile':.995,'train_claims':100,'model':'test'}

    frame = pd.DataFrame({'DrivAge':[25,26,30,31,79], 'BonusMalus':[100,100,100,110,160], 'Density':100., 'Exposure':.5, 'RegionGroup':['R1','R1','R2','R2','R1']})
    rate, mean, body, tail = predict_factors(frame,tariff,meta)

    np.testing.assert_allclose(rate,[.3,.15,.3,.3,.15])
    np.testing.assert_allclose(mean,[4000,4000,4000,3200*1.1,3200*1.1**5])
    np.testing.assert_allclose(tail, rate*500)
    bad = frame.assign(RegionGroup='*')
    with pytest.raises(ValueError,match='Unknown tariff class'):
        predict_factors(bad,tariff,meta)

    empty_coefficients = pd.DataFrame(columns=['component', 'term', 'beta', 'factor'])
    export_tariff_workbook(tariff, {'tariff': meta, 'seed': 123, 'generated_policies': 6500},
                           empty_coefficients, tmp_path/'test.xlsx')

    book = load_workbook(tmp_path/'test.xlsx')
    sheet = book['Calculator']
    assert sheet['A8'].value == 'RegionGroup'
    assert 'EXACT' in sheet['B9'].value
    assert 'D5' in next(row[1].value for row in sheet.iter_rows() if row[0].value=='Capped mean severity')
    book.close()

def test_presentation_updates_parameters(tmp_path):
    reference = Path(__file__).resolve().parents[1] / 'tariff'
    result = json.loads((reference/'SYNTHETIC_metrics.json').read_text(encoding='utf-8'))
    tariff = pd.read_csv(reference/'SYNTHETIC_tariff.csv')
    coefficients = pd.read_csv(reference/'SYNTHETIC_coefficients.csv')

    result['seed'] = 321
    result['tariff']['base_frequency'] *= 1.1
    mask = (coefficients.component == 'frequency') & (coefficients.term == 'Intercept')
    coefficients.loc[mask, 'beta'] += np.log(1.1)
    coefficients.loc[mask, 'factor'] *= 1.1
    destination = tmp_path/'changed.xlsx'
    export_tariff_workbook(tariff, result, coefficients, destination)
    book = load_workbook(destination)
    try:
        sheet = book['Tariffaktoren']
        assert sheet['B5'].value == pytest.approx(result['tariff']['base_frequency'])
        assert sheet['D33'].value == pytest.approx(result['tariff']['base_frequency'])
        assert '321' in sheet['A3'].value
        assert '941,14' in book['Erlaeuterungen']['B6'].value
        assert book['Rechenweg']['T6'].data_type == 'f'
    finally:
        book.close()


def test_workbook_provenance_and_theme():
    reference = Path(__file__).resolve().parents[1] / 'tariff' / 'SYNTHETIC_calculator.xlsx'
    with ZipFile(reference) as archive:
        theme = ET.fromstring(archive.read('xl/theme/theme1.xml'))
        assert theme.get('name') == 'Actuarial Pricing'
        ns = {'a': 'http://schemas.openxmlformats.org/drawingml/2006/main'}
        for element in ('clrScheme', 'fmtScheme'):
            assert theme.find(f'a:themeElements/a:{element}', ns).get('name') == 'Actuarial Pricing'

    book = load_workbook(reference)
    try:
        assert book['Tariffaktoren']['A41'].value == 'https://github.com/erik-boening/Motor-Insurance-Pricing'
        assert book['Erlaeuterungen']['A35'].value == 'https://github.com/erik-boening/Motor-Insurance-Pricing'
        assert book['Tariffaktoren']['A3'].value == 'Parameter des synthetischen Tarifs · Seed 123'
        assert book['Tariffaktoren']['A40'].value == (
            'Quelle: SYNTHETIC_metrics.json, SYNTHETIC_tariff.csv und SYNTHETIC_coefficients.csv aus demselben Export.'
        )
        assert book['Erlaeuterungen']['B6'].value.startswith('Ausgangsprofil im Tarifrechner:')
        assert book['Tarifvergleich']['A3'].value.startswith('Die blau hinterlegten Werte sind veränderbar.')
        assert book['Erlaeuterungen']['A33'].value == (
            'Quelle: synthetischer Tarif, Seed 123. Modellwahrheit: src/synthetic.py; '
            'Koeffizienten aus dem Tarifexport.'
        )
    finally:
        book.close()
