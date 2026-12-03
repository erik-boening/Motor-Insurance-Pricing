import json
import subprocess
import sys
import pytest
from src.portfolio_snapshot import FILES, MANIFEST, digest, verify


def test_tampered_snapshot_rejected_even_under_optimization(tmp_path):
    metrics = {"SYNTHETIC_TEST_ONLY": True, "generated_policies": 6500, "seed": 123}
    for name in FILES:
        (tmp_path / name).write_text("fixture", encoding="utf-8")
    (tmp_path / "SYNTHETIC_metrics.json").write_text(json.dumps(metrics), encoding="utf-8")
    manifest = dict(metrics, sha256={name: digest(tmp_path / name) for name in FILES})
    (tmp_path / MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")
    verify(tmp_path)
    (tmp_path / "SYNTHETIC_tariff.csv").write_text("tampered", encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256 mismatch: SYNTHETIC_tariff.csv"):
        verify(tmp_path)
    result = subprocess.run(
        [sys.executable, "-O", "-m", "src.portfolio_snapshot", "--output", str(tmp_path), "--verify"],
        capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "SHA-256 mismatch: SYNTHETIC_tariff.csv" in result.stderr
