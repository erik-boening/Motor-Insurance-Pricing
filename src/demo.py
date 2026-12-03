"""Run the current tariff, or reproduce the historical synthetic demo."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.metrics import mean_tweedie_deviance
from .synthetic import synthetic_data
from .load import load_joined
from .prepare import prepare
from .models import model_frequency, model_severity, tariff_table, predict_premium
from .evaluation import evaluate
from .nested_validation import inner_cv
from .calculator import build_calculator

def run(output, n=6500, seed=123, cv=False):
    """Historical pipeline retained for snapshot reproduction."""
    output = Path(output)
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError("Choose an empty output directory; existing evidence is never overwritten.")
    output.mkdir(parents=True, exist_ok=True)
    raw, claims = synthetic_data(n=n, seed=seed)
    joined, claims, _ = load_joined(raw, claims)
    train, test, decisions = prepare(joined, claims, seed=seed,
                                    min_region_exposure=40, min_brand_exposure=40)
    if not set(train.IDpol).isdisjoint(test.IDpol):
        raise ValueError("TRAIN and TEST overlap")
    # Fixed illustrative specification, not a claim of optimality on real data.
    if cv:
        fold, rank = inner_cv(train, claims, n_folds=3, seed=seed,
                              quantiles=(.995, .999), severity_steps=(2, 3),
                              min_region_exposure=40, min_brand_exposure=40)
        fold.to_csv(output / "SYNTHETIC_cv_folds.csv", index=False)
        rank.to_csv(output / "SYNTHETIC_cv_ranking.csv", index=False)
    frequency, fc = model_frequency(train, decisions["references"])
    severity, sc = model_severity(train, decisions["references"], selected_step=2)
    tariff, meta = tariff_table(frequency, severity, train, decisions)
    def premium(frame):
        return predict_premium(frequency, severity, frame, meta)
    metrics, lift, _, lorenz = evaluate(
        train, test, frequency, severity, premium,
        train.ClaimNb.sum()/train.Exposure.sum())
    metrics["test"]["tweedie_deviance_p1_5"] = float(mean_tweedie_deviance(
        test.ClaimAmount/test.Exposure, premium(test), power=1.5,
        sample_weight=test.Exposure))
    result = {"SYNTHETIC_TEST_ONLY": True, "seed": seed, "generated_policies": n,
              "fixed_gamma_step": 2, "cap_quantile": .995, "metrics": metrics}
    (output / "SYNTHETIC_metrics.json").write_text(
        json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
    tariff.to_csv(output / "SYNTHETIC_tariff.csv", index=False)
    fc.to_csv(output / "SYNTHETIC_frequency_models.csv", index=False)
    sc.to_csv(output / "SYNTHETIC_severity_models.csv", index=False)
    build_calculator(tariff, meta, output / "SYNTHETIC_calculator.xlsx")
    fig, ax = plt.subplots(figsize=(8,4.5))
    ax.plot(lift.dezil, lift.observed_frequency, "o-", label="Observed")
    ax.plot(lift.dezil, lift.predicted_frequency, "s--", label="Predicted")
    ax.set(title="SYNTHETIC — frequency lift (hold-out)", xlabel="Exposure decile",
           ylabel="Claims per risk year")
    ax.legend(); fig.tight_layout(); fig.savefig(output/"SYNTHETIC_lift.png", dpi=160); plt.close(fig)
    fig, ax = plt.subplots(figsize=(6,5))
    ax.plot([0,1],[0,1], "--", label="No discrimination")
    ax.plot(lorenz.exposure_share, lorenz.claims_share, label="Model")
    ax.set(title="SYNTHETIC — loss concentration (hold-out)", xlabel="Exposure share", ylabel="Loss share")
    ax.legend(); fig.tight_layout(); fig.savefig(output/"SYNTHETIC_lorenz.png", dpi=160); plt.close(fig)
    t = metrics["test"]
    (output/"SYNTHETIC_report.md").write_text(
        f"# Synthetic demonstration — NOT empirical results\n\n"
        f"Generated policies: {n}; hold-out policies: {t['policies']}.\n\n"
        f"Poisson deviance: {t['poisson_deviance']:.5f}; null: {t['poisson_null_deviance']:.5f}.\n\n"
        f"Hold-out loss A/E: {t['actual_expected_premium']:.4f}.\n\n"
        f"Exposure-weighted Tweedie deviance (p=1.5): {t['tweedie_deviance_p1_5']:.4f}.\n\n"
        "The simulation illustrates the workflow only. No market or empirical performance claims. "
        "The Gamma-2 / 99.5% specification is fixed before test evaluation. "
        "Optional CV compares alternatives on training folds; it does not select the reported model.\n",
        encoding="utf-8")
    return result

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", default="results")
    p.add_argument("--n", type=int, default=6500)
    p.add_argument("--seed", type=int, default=123)
    version = p.add_mutually_exclusive_group()
    version.add_argument("--legacy", action="store_true", help="Reproduce the historical tariff")
    version.add_argument("--fixed", action="store_true", help="Reproduce the fixed reduced tariff")
    p.add_argument("--cv", action="store_true", help="Historical CV (requires --legacy)")
    a = p.parse_args()
    if a.n < 2000:
        p.error("Use at least 2000 simulated policies")
    if a.legacy:
        run(a.output, a.n, a.seed, a.cv)
    else:
        if a.cv:
            p.error("Use --legacy --cv or run src.selection separately")
        if a.fixed:
            from .current_tariff import run as run_current
        else:
            from .selected_tariff import run as run_current
        run_current(a.output, a.n, a.seed)

if __name__ == "__main__":
    main()
