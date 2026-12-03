"""Fill the reviewed Excel layout from the fitted tariff; retain the generic export."""
from math import log2
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.workbook.properties import CalcProperties

from .selected_calculator import build_selected_calculator

TEMPLATE = Path(__file__).resolve().parents[1] / 'tariff' / 'SYNTHETIC_calculator.xlsx'
SHEETS = ['Tarifrechner', 'Tarifvergleich', 'Tariffaktoren', 'Erlaeuterungen', 'Rechenweg']
PARAMETERS = {
    'B5': 'base_frequency', 'B6': 'base_severity', 'B7': 'calibration_body',
    'B8': 'excess_per_claim', 'B9': 'cap', 'B10': 'quantile',
    'B11': 'frequency_cut', 'B12': 'severity_cut',
}
FACTOR_ROWS = {
    ('DrivAge', '18'): 25, ('DrivAge', '26'): 26, ('DrivAge', '31'): 27,
    ('BonusMalusStep', 'unit'): 28, ('logDensityCentered', 'unit'): 29,
}
COEFFICIENT_ROWS = {
    ('frequency', 'Intercept'): 33, ('frequency', 'DrivAge>25'): 34,
    ('frequency', 'BonusMalusStep'): 35, ('frequency', 'logDensityCentered'): 36,
    ('severity', 'Intercept'): 37, ('severity', 'DrivAge>30'): 38,
}


def german_number(value, decimals=2):
    return f'{value:,.{decimals}f}'.replace(',', ' ').replace('.', ',').replace(' ', '.')


def matches_layout(meta, factors, coefficients):
    """The illustrated age transitions are part of the reviewed layout."""
    return (meta.get('frequency_cut') == 25 and meta.get('severity_cut') == 30
            and set(meta.get('frequency_features', ())) == {'DrivAgeBand', 'BonusMalusStep', 'logDensityCentered'}
            and set(meta.get('severity_features', ())) == {'DrivAgeBand'}
            and set(factors) == set(FACTOR_ROWS)
            and set(coefficients) == set(COEFFICIENT_ROWS))


def update_notes(book, result, factors):
    meta = result['tariff']
    seed, n = result['seed'], result['generated_policies']
    train, test = result['metrics']['train'], result['metrics']['test']
    annual_rate = (meta['base_frequency'] * factors['DrivAge', '31'][0]
                   * factors['logDensityCentered', 'unit'][0] ** log2(50))
    mean = meta['base_severity'] * factors['DrivAge', '31'][1]
    premium = annual_rate * (meta['calibration_body'] * mean + meta['excess_per_claim'])
    params = book['Tariffaktoren']
    params['A3'] = f'Parameter des synthetischen Tarifs · Seed {seed}'
    params['A40'] = 'Quelle: SYNTHETIC_metrics.json, SYNTHETIC_tariff.csv und SYNTHETIC_coefficients.csv aus demselben Export.'
    params['A41'] = 'https://github.com/erik-boening/Motor-Insurance-Pricing'
    notes = book['Erlaeuterungen']
    notes['A35'] = params['A41'].value

    notes['B6'] = ('Ausgangsprofil im Tarifrechner: Alter 35, Bonus-Malus 100, Dichte 5.000, Dauer 1: '
                   f'jährlicher Bedarf ca. {german_number(premium)} EUR.')

    notes['B20'] = ('Gewichtetes Gamma-GLM mit Log-Link für die gekappte mittlere Einzelschadenhöhe. '
                    f'Kappung bei {german_number(meta["cap"])} EUR '
                    f'(TRAIN-Quantil {german_number(100*meta["quantile"], 1)} %).')
    
    notes['B24'] = ('c ist das Verhältnis beobachteter zu vor Kalibrierung geschätzter Summe gekappter Schäden '
                    f'in TRAIN. c ≈ {german_number(meta["calibration_body"], 6)}. Der Großschadenexzess bleibt separat.')

    notes['A30'] = (f'{german_number(n, 0)} synthetische Policen, davon {german_number(train["policies"], 0)} TRAIN '
                    f'und {german_number(test["policies"], 0)} TEST. {meta["parameters"]} GLM-Parameter. '
                    'Der Generator ist bekannt und die Auswahl der Kandidaten ist generatorinformiert. '
                    f'A/E im TEST: {german_number(test["ae"], 4)}; relativer Oracle-RMSE '
                    f'{german_number(100*test["relative_rmse"])} %. Keine externe Validierung. '
                    'Sprunghafte Altersfaktoren und der seltene Großschadenexzess sind wesentliche Einschränkungen.')

    notes['A33'] = (f'Quelle: synthetischer Tarif, Seed {seed}. Modellwahrheit: src/synthetic.py; '
                    'Koeffizienten aus dem Tarifexport.')


def export_tariff_workbook(tariff, result, coefficients, destination):
    meta = result['tariff']
    factors = {(r.feature, str(r.level)): (r.frequency_factor, r.severity_factor)
               for r in tariff.itertuples(index=False)}
    estimates = {(r.component, r.term): (r.beta, r.factor)
                 for r in coefficients.itertuples(index=False)}

    if not matches_layout(meta, factors, estimates):
        build_selected_calculator(tariff, meta, destination, result['seed'], result['generated_policies'])
        return

    book = load_workbook(TEMPLATE)
    try:
        if book.sheetnames != SHEETS:
            raise ValueError('The reviewed five-sheet Excel template is missing')
        sheet = book['Tariffaktoren']
        for cell, key in PARAMETERS.items():
            sheet[cell] = meta[key]
        for key, row in FACTOR_ROWS.items():
            sheet[f'C{row}'], sheet[f'D{row}'] = factors[key]
        for key, row in COEFFICIENT_ROWS.items():
            sheet[f'C{row}'], sheet[f'D{row}'] = estimates[key]

        update_notes(book, result, factors)
        book.calculation = CalcProperties(calcMode='auto', fullCalcOnLoad=True, forceFullCalc=True)
        book.save(destination)
    finally:
        book.close()
