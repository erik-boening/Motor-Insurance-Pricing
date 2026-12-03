"""Check the approved presentation files and their numerical source."""
import hashlib
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FIGURES = ROOT / 'docs' / 'figures'
HASHES = {
    '01_schadenhaeufigkeit.svg': 'd6b8e82ec7aab035726cfcea97520483c1ed2108710f8c51910fea1fefeed1c5',
    '02_schadenbedarf.svg': 'e1d35e8521bbf28a3929f26539fcba94390b177456eabdd6b8add4d4c2def13b',
    '03_modellkomplexitaet.svg': '98ad8cd393c7101369ff5266815166b9ea75e370f7d397900210b0a19d156f28',
    'age_study_runs.csv': 'a792b93adcacac78ddd839fa6f4f1ce7d6b7d658d155c9e3684f0399ad18ee62',
}


def test_approved_figures():
    for name, digest in HASHES.items():
        assert hashlib.sha256((FIGURES / name).read_bytes()).hexdigest() == digest
        if name.endswith('.svg'):
            assert ET.parse(FIGURES / name).getroot().tag.endswith('}svg')


def test_reproduce_figures(tmp_path):
    subprocess.run([sys.executable, str(FIGURES / 'visualisierungen.py'),
                    '--output', str(tmp_path)], cwd=ROOT, check=True)
    profiles = pd.read_csv(tmp_path / 'altersprofile.csv')
    assert profiles.age.tolist() == list(range(18, 80))
    row = profiles.loc[profiles.age == 35].iloc[0]
    np.testing.assert_allclose([row.premium, row.true_premium],
                               [855.5862120721137, 815.6054119837429], rtol=1e-10)
    summary = pd.read_csv(tmp_path / 'studienmediane.csv').set_index(['n', 'method'])
    assert len(summary) == 10
    for n, rmse, parameters in [(6500, 9.899, 6), (25000, 5.228, 6)]:
        row = summary.loc[n, 'cv_merged']
        assert abs(row.rmse_percent - rmse) < .0005
        assert row.parameters == parameters
    for name in HASHES:
        if name.endswith('.svg'):
            assert ET.parse(tmp_path / name).getroot().tag.endswith('}svg')
