from openpyxl import load_workbook
import pytest
from src.demo import run

def test_synthetic_outputs(tmp_path):
    dest = tmp_path / "generated"
    result = run(dest, n=2500, seed=77)
    assert result["SYNTHETIC_TEST_ONLY"] is True
    assert result["metrics"]["train"]["actual_expected_premium"] == pytest.approx(1)
    assert all(p.name.startswith("SYNTHETIC_") for p in dest.iterdir())
    wb = load_workbook(dest / "SYNTHETIC_calculator.xlsx")
    ws = wb["Calculator"]
    assert ws["B17"].value == "=SUM(B15:B16)"
    assert ws["B18"].value == "=B12*B17"
    assert "VLOOKUP" in ws["C4"].value
    with pytest.raises(ValueError, match="empty output"):
        run(dest)


def test_excel_dropdowns_use_unambiguous_text_and_matching_factors(tmp_path):
    from src.prepare import CATEGORICAL
    from src.calculator import display_label
    dest = tmp_path / "dropdowns"
    run(dest, n=2500, seed=77)
    wb = load_workbook(dest / "SYNTHETIC_calculator.xlsx")
    ws = wb["Calculator"]
    keys = {row[0]: row[1] for row in
            wb["Factors"].iter_rows(min_row=2, values_only=True)}
    for row, feature in enumerate(CATEGORICAL, start=4):
        entry = ws.cell(row, 2)
        assert entry.number_format == "@"
        assert entry.data_type == "s"
        dv = next(d for d in ws.data_validations.dataValidation
                  if entry.coordinate in d)
        assert dv.formula1 == f"=Options_{feature}"
        sheet, address = next(wb.defined_names[f"Options_{feature}"].destinations)
        cells = [cell for line in wb[sheet][address] for cell in line]
        assert all(cell.data_type == "s" and cell.number_format == "@" for cell in cells)
        assert all(f"{feature}|{cell.value}" in keys for cell in cells)
        assert entry.value in {cell.value for cell in cells}
    assert display_label("VehAgeBand", "1-3") == "1-3 Jahre"
    assert "VehAgeBand|1-3 Jahre" in keys
    assert display_label("VehPowerBand", "6-7") == "Klasse 6-7"
    assert all(ws[f"B{i}"].data_type == "n" for i in (10, 11, 12))


def test_legacy_cv_matches_reference(tmp_path):
    """The shared GLM fitter must preserve the historical numerical results."""
    from pathlib import Path
    import pandas as pd

    output = tmp_path / "legacy"
    run(output, n=6500, seed=123, cv=True)
    reference = Path(__file__).resolve().parents[1] / "archive" / "legacy"
    for name in ("frequency_models", "severity_models", "cv_folds", "cv_ranking", "tariff"):
        filename = f"SYNTHETIC_{name}.csv"
        pd.testing.assert_frame_equal(
            pd.read_csv(output / filename),
            pd.read_csv(reference / filename),
            check_dtype=False, check_exact=False, rtol=1e-8, atol=1e-10,
        )
