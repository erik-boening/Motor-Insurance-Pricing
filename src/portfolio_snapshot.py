"""Build only the allowlisted synthetic portfolio snapshots, with provenance."""
import argparse
import hashlib
import json
import platform
import subprocess
import tempfile
from importlib.metadata import version
from pathlib import Path

from .demo import run

FILES = (
    "SYNTHETIC_report.md", "SYNTHETIC_metrics.json", "SYNTHETIC_tariff.csv",
    "SYNTHETIC_frequency_models.csv", "SYNTHETIC_severity_models.csv",
    "SYNTHETIC_cv_folds.csv", "SYNTHETIC_cv_ranking.csv",
    "SYNTHETIC_calculator.xlsx", "SYNTHETIC_lift.png", "SYNTHETIC_lorenz.png",
)
MANIFEST = "SYNTHETIC_manifest.json"

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def build(destination, source_commit):
    destination = Path(destination)
    if destination.exists() and (not destination.is_dir() or any(destination.iterdir())):
        raise ValueError("Snapshot target must be empty")
    with tempfile.TemporaryDirectory(prefix="portfolio_synthetic_") as temp:
        generated = Path(temp) / "results"
        result = run(generated, n=6500, seed=123, cv=True)
        if result.get("SYNTHETIC_TEST_ONLY") is not True:
            raise RuntimeError("Only explicitly synthetic output is allowed")
        if set(p.name for p in generated.iterdir()) != set(FILES):
            raise RuntimeError("Unexpected generated artifacts")
        destination.mkdir(parents=True, exist_ok=True)
        for name in FILES:
            (destination / name).write_bytes((generated / name).read_bytes())
    manifest = {
        "SYNTHETIC_TEST_ONLY": True,
        "source_commit": source_commit,
        "generated_policies": 6500,
        "seed": 123,
        "python": platform.python_version(),
        "packages": {p: version(p) for p in (
            "numpy", "pandas", "scipy", "scikit-learn", "statsmodels",
            "matplotlib", "openpyxl")},
        "sha256": {name: digest(destination/name) for name in FILES},
    }
    (destination/MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest

def verify(destination):
    destination = Path(destination)
    manifest = json.loads((destination/MANIFEST).read_text(encoding="utf-8"))
    if manifest.get("SYNTHETIC_TEST_ONLY") is not True:
        raise ValueError("Manifest is not marked synthetic")
    if set(manifest.get("sha256", {})) != set(FILES):
        raise ValueError("Manifest artifact list differs from expected files")
    if set(p.name for p in destination.iterdir()) != set(FILES) | {MANIFEST}:
        raise ValueError("Snapshot directory contains missing or unexpected files")
    for name in FILES:
        if digest(destination/name) != manifest["sha256"][name]:
            raise ValueError(f"SHA-256 mismatch: {name}")
    metrics = json.loads((destination/"SYNTHETIC_metrics.json").read_text(encoding="utf-8"))
    if metrics.get("SYNTHETIC_TEST_ONLY") is not True:
        raise ValueError("Metrics are not marked synthetic")
    for field in ("generated_policies", "seed"):
        if field not in metrics or field not in manifest or metrics[field] != manifest[field]:
            raise ValueError(f"Manifest/metrics mismatch: {field}")
    print("Synthetic snapshot verified: 10 artifacts and manifest.")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", default="archive/legacy")
    p.add_argument("--verify", action="store_true")
    args = p.parse_args()
    if not args.verify:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        build(args.output, commit)
    verify(args.output)

if __name__ == "__main__":
    main()
