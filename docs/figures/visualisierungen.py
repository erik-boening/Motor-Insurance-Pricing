"""Erzeuge drei Präsentationsgrafiken aus dem archivierten synthetischen Tarif."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, MultipleLocator
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
BLUE = '#173B56'
GRAY = '#687885'
INK = '#24323D'
GRID = '#E2E8ED'
METHODS = {
    'legacy': ('Ursprüngliches Modell', 'o'),
    'fixed': ('Feste reduzierte Spezifikation', 's'),
    'cv_min': ('CV-Minimum (alter Satz)', '^'),
    'cv_1se': ('1-SE (alter Satz)', 'D'),
    'cv_merged': ('1-SE (erweiterter Satz)', '*'),
}


def number(value, decimals=0):
    return f'{value:,.{decimals}f}'.replace(',', ' ').replace('.', ',').replace(' ', '.')


def age_profiles(data, density):
    """Referenzprofile: Bonus-Malus 100, ein volles Versicherungsjahr."""
    meta = json.loads((data / 'SYNTHETIC_metrics.json').read_text(encoding='utf-8'))
    tariff = pd.read_csv(data / 'SYNTHETIC_tariff.csv')
    model = meta['tariff']
    if (meta['seed'] != 123 or (model['frequency_cut'], model['severity_cut']) != (25, 30)
            or set(tariff.feature) != {'DrivAge', 'BonusMalusStep', 'logDensityCentered'}):
        raise ValueError('Die Grafik ist für den veröffentlichten Tarif ohne weitere Kategorien bestimmt.')
    age = np.arange(18, 80)
    groups = tariff.loc[tariff.feature == 'DrivAge'].copy()
    groups['level'] = groups.level.astype(int)
    groups = groups.sort_values('level')
    index = np.searchsorted(groups.level, age, side='right') - 1
    density_factors = tariff.loc[tariff.feature == 'logDensityCentered'].iloc[0]
    power = np.log2(density / 100)
    frequency = model['base_frequency'] * groups.frequency_factor.to_numpy()[index]
    frequency *= density_factors.frequency_factor ** power
    severity = model['base_severity'] * groups.severity_factor.to_numpy()[index]
    severity *= density_factors.severity_factor ** power
    premium = frequency * (model['calibration_body'] * severity + model['excess_per_claim'])

    # Bekannte Mittelwertstruktur aus src/synthetic.py; keine Neuschätzung.
    young = age < 26
    true_frequency = .14 * (1 + .9 * young) * (density / 100) ** .09
    true_severity = 3600 * (1 + .15 * young) * (1 + .002 * 69)
    return pd.DataFrame({'age': age, 'frequency': frequency,
                         'capped_severity': severity, 'premium': premium,
                         'true_frequency': true_frequency,
                         'true_premium': true_frequency * true_severity})


def study_summary(study):
    runs = pd.read_csv(study)
    if runs.duplicated(['n', 'seed', 'method']).any():
        raise ValueError('Doppelte Studienzeile')
    counts = runs.groupby(['n', 'seed']).method.agg(set)
    if not counts.map(lambda m: m == set(METHODS)).all():
        raise ValueError('Unvollständiger Methodenvergleich')
    if counts.groupby(level=0).size().to_dict() != {6500: 30, 25000: 20}:
        raise ValueError('Unerwartete Replikationszahl')
    if not np.isfinite(runs[['parameters', 'relative_rmse']]).all().all():
        raise ValueError('Fehlende Kennzahlen')
    medians = runs.groupby(['n', 'method'])[['parameters', 'relative_rmse']].median()
    return medians.assign(rmse_percent=100 * medians.relative_rmse).reset_index()


def setup():
    plt.rcParams.update({
        'font.family': 'DejaVu Sans', 'font.size': 11,
        'text.color': INK, 'axes.labelcolor': INK, 'axes.edgecolor': GRAY,
        'xtick.color': GRAY, 'ytick.color': GRAY, 'axes.spines.top': False,
        'axes.spines.right': False, 'axes.axisbelow': True,
        'svg.fonttype': 'path', 'svg.hashsalt': 'actuarial-pricing-presentation',
        'figure.facecolor': 'white', 'savefig.facecolor': 'white',
    })


def heading(fig, title, subtitle):
    fig.text(.10, .94, title, fontsize=22, fontweight='bold', color=BLUE, va='top')
    fig.text(.10, .875, subtitle, fontsize=11, color=GRAY, va='top')


def save(fig, output, stem):
    fig.savefig(output / f'{stem}.svg', metadata={'Date': None, 'Creator': 'Matplotlib'})
    fig.savefig(output / f'{stem}.png', dpi=180, metadata={'Software': 'Matplotlib'})
    plt.close(fig)


def age_chart(profiles, output, key, truth_key, title, unit, stem, decimals):
    fig, ax = plt.subplots(figsize=(11, 5.4))
    fig.subplots_adjust(left=.10, right=.95, top=.76, bottom=.22)
    heading(fig, title, 'Bonus-Malus 100 · Dichte 5.000 Einwohner/km² · ein Versicherungsjahr')
    edges = np.arange(17.5, 80.5)
    ax.stairs(profiles[key], edges, baseline=None, color=BLUE, linewidth=2.8, label='GLM-Tarif')
    ax.stairs(profiles[truth_key], edges, baseline=None, color=GRAY, linewidth=2.3,
              linestyle='--', label='Wahrer Erwartungswert (Simulation)')
    ax.set(xlim=(17.5, 79.5), ylim=(0, max(profiles[key].max(), profiles[truth_key].max()) * 1.24),
           xlabel='Fahreralter (Jahre)', ylabel=unit)
    ax.set_xticks([18, 25, 30, 40, 50, 60, 70, 79])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: number(x, decimals)))
    ax.grid(axis='y', color=GRID)
    for boundary in ([25.5] if key == 'frequency' else [25.5, 30.5]):
        ax.axvline(boundary, color=GRAY, linewidth=.9, linestyle=':', alpha=.65)
    ax.legend(loc='upper right', frameon=False, fontsize=10)
    old = profiles.loc[profiles.age == 35].iloc[0]
    delta = 100 * (old[key] / old[truth_key] - 1)
    ax.text(.98, .04, f'Beispiel mit 35 Jahren: {number(abs(delta), 1)} % {"über" if delta >= 0 else "unter"} Modellwahrheit',
            transform=ax.transAxes, ha='right', va='bottom', color=BLUE, fontsize=10)
    fig.text(.10, .075, 'Synthetischer Beispielbestand · Seed 123 · Altersstufen bei ganzzahligen Jahren',
             fontsize=10, color=GRAY)
    fig.text(.10, .035, 'Gezeigt werden Punktschätzungen, keine Unsicherheits- oder Prognoseintervalle.',
             fontsize=9, color=GRAY)
    save(fig, output, stem)


def complexity_chart(summary, output):
    fig, axes = plt.subplots(1, 2, figsize=(12, 6.4), sharex=True, sharey=True)
    fig.subplots_adjust(left=.09, right=.96, top=.74, bottom=.30, wspace=.15)
    heading(fig, 'Modellkomplexität und Schätzfehler',
            'Median der Parameterzahl und des relativen Prämien-RMSE je Verfahren')
    for ax, n, repetitions in zip(axes, (6500, 25000), (30, 20)):
        ax.set_title(f'{number(n)} Policen · {repetitions} Replikationen', loc='left',
                     fontsize=13, fontweight='bold', pad=12)
        panel = summary.loc[summary.n == n].set_index('method')
        for method, (label, marker) in METHODS.items():
            row = panel.loc[method]
            current = method == 'cv_merged'
            ax.scatter(row.parameters, row.rmse_percent, marker=marker,
                       s=210 if current else 80, color=BLUE if current else GRAY,
                       edgecolors='white', linewidths=.7, zorder=3, label=label)
            offset = {'legacy': (-8, 10), 'fixed': (7, -13), 'cv_min': (7, 9),
                      'cv_1se': (-7, 10), 'cv_merged': (8, -9)}[method]
            ax.annotate(number(row.rmse_percent, 2) + ' %',
                        (row.parameters, row.rmse_percent), xytext=offset,
                        textcoords='offset points', ha='right' if offset[0] < 0 else 'left',
                        va='bottom' if offset[1] > 0 else 'top',
                        color=BLUE if current else INK, fontsize=10,
                        fontweight='bold' if current else 'normal')
        ax.set(xlim=(0, 35), ylim=(0, 22), xlabel='Median der GLM-Parameterzahl')
        ax.xaxis.set_major_locator(MultipleLocator(5))
        ax.yaxis.set_major_locator(MultipleLocator(5))
        ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: number(x) + ' %'))
        ax.grid(color=GRID, linewidth=.8)
    axes[0].set_ylabel('Median des relativen RMSE')
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc='lower center', bbox_to_anchor=(.52, .12),
               ncol=3, frameon=False, fontsize=10, columnspacing=1.5)
    fig.text(.09, .065, 'Niedrigere Werte sind günstiger. Die Mediane werden pro Kennzahl separat berechnet.',
             fontsize=10, color=GRAY)
    fig.text(.09, .025, 'Generatorinformierte Kandidatenmenge · 50 simulierte Bestände · keine externe Validierung.',
             fontsize=10, color=GRAY)
    save(fig, output, '03_modellkomplexitaet')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, default=ROOT / 'tariff')
    parser.add_argument('--study', type=Path, default=HERE / 'age_study_runs.csv')
    parser.add_argument('--output', type=Path, default=ROOT / 'results' / 'visualisierungen')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    setup()
    # Gegenprobe beim alten Referenzprofil (Dichte 100).
    original = pd.read_csv(args.data / 'SYNTHETIC_oracle_profiles.csv')
    check = age_profiles(args.data, 100)
    np.testing.assert_array_equal(check.age, original.age)
    for actual, expected in [('frequency', 'frequency'), ('capped_severity', 'capped_severity'),
                             ('premium', 'premium'), ('true_premium', 'oracle')]:
        np.testing.assert_allclose(check[actual], original[expected], rtol=1e-12, atol=1e-12)
    profiles = age_profiles(args.data, 5000)
    summary = study_summary(args.study)
    age_chart(profiles, args.output, 'frequency', 'true_frequency',
              'Schadenhäufigkeit nach Fahreralter', 'Schäden je Risikojahr',
              '01_schadenhaeufigkeit', 2)
    age_chart(profiles, args.output, 'premium', 'true_premium',
              'Schadenbedarf nach Fahreralter', 'EUR je Risikojahr',
              '02_schadenbedarf', 0)
    complexity_chart(summary, args.output)
    profiles.to_csv(args.output / 'altersprofile.csv', index=False)
    summary.to_csv(args.output / 'studienmediane.csv', index=False)


if __name__ == '__main__':
    main()
