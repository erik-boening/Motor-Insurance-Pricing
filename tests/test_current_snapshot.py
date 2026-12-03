"""Check visible aggregate artifacts against a fresh run."""
import json
from pathlib import Path

import pandas as pd
import pytest
from openpyxl import load_workbook

from src.current_tariff import run


def test_visible_current_snapshot(tmp_path):
    reference = Path(__file__).resolve().parents[1] / 'archive' / 'fixed'
    run(tmp_path)
    assert {p.name for p in tmp_path.iterdir()} == {p.name for p in reference.iterdir()}
    for name in ('tariff', 'coefficients', 'lift', 'oracle_profiles'):
        filename = f'SYNTHETIC_{name}.csv'
        pd.testing.assert_frame_equal(pd.read_csv(tmp_path / filename),
                                      pd.read_csv(reference / filename),
                                      check_dtype=False, check_exact=False,
                                      rtol=1e-8, atol=1e-10)
    filename = 'SYNTHETIC_metrics.json'
    pd.testing.assert_frame_equal(
        pd.json_normalize(json.loads((tmp_path / filename).read_text(encoding='utf-8'))),
        pd.json_normalize(json.loads((reference / filename).read_text(encoding='utf-8'))),
        check_dtype=False, check_exact=False, rtol=1e-8, atol=1e-10)
    filename = 'SYNTHETIC_lift.svg'
    assert (tmp_path / filename).read_text(encoding='utf-8') == (reference / filename).read_text(encoding='utf-8')
    filename = 'SYNTHETIC_calculator.xlsx'
    with_books = [load_workbook(path / filename) for path in (tmp_path, reference)]
    try:
        actual, expected = with_books
        assert actual.sheetnames == expected.sheetnames
        for name in actual.sheetnames:
            assert actual[name].max_row == expected[name].max_row
            assert actual[name].max_column == expected[name].max_column
            for row in expected[name].iter_rows():
                for cell in row:
                    value = actual[name][cell.coordinate].value
                    if isinstance(cell.value, (int, float)):
                        assert value == pytest.approx(cell.value, rel=1e-8, abs=1e-10)
                    else:
                        assert value == cell.value
    finally:
        for book in with_books:
            book.close()
