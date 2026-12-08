"""Validate actual generated data, schedule evidence and API responses."""
import json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "outputs"
checks = []


def check(name, condition, detail):
    checks.append({"check": name, "passed": bool(condition), "detail": detail})


if __name__ == "__main__":
    raw = pd.read_csv(ROOT / "data/Telco-Customer-Churn.csv")
    clean = pd.read_csv(OUT / "cleaned.csv")
    normalized = pd.read_csv(OUT / "normalized.csv")
    summary = json.loads((OUT / "run_summary.json").read_text())
    model = json.loads((OUT / "model_evaluation.json").read_text())
    check("Source records preserved", len(raw) == len(clean) == 7043 and clean.customerID.is_unique,
          "7,043 unique customer IDs; no unexplained row loss")
    check("Missing numeric values handled", pd.to_numeric(raw.TotalCharges, errors="coerce").isna().sum() == 11
          and clean.isna().sum().sum() == 0, "11 original numeric blanks; zero missing cells after cleaning")
    numeric = normalized[["tenure", "MonthlyCharges", "TotalCharges"]].to_numpy()
    check("Normalization bounds", np.isfinite(numeric).all() and numeric.min() >= -1e-10
          and numeric.max() <= 1+1e-10, "All normalized numeric values finite and within [0, 1]")
    check("Tenure bins cover input", clean.TenureGroup.notna().all() and clean.TenureGroup.nunique() == 4,
          "All records belong to one of four tenure groups")
    check("Model split accounting", model["training_rows"] + model["test_rows"] == len(raw)
          and np.array(model["confusion_matrix_labels_No_Yes"]).sum() == model["test_rows"],
          "Train/test sizes and confusion-matrix totals reconcile")
    check("Chart outputs", len(list(OUT.glob("0[1-7]_*.png"))) == 7, "Seven actual EDA/importance PNGs")
    evidence = json.loads((OUT / "evidence/local/scheduled_runs.json").read_text())
    check("Real automatic schedule", len(evidence["completed_scheduled_runs"]) >= 3 and
          all(r["auto_scheduled"] and r["state_type"] == "COMPLETED" for r in evidence["completed_scheduled_runs"])
          and all(t == 120 for t in evidence["scheduled_intervals_seconds"]),
          "At least three completed automatic runs; expected starts spaced 120 seconds apart")
    api_records = [json.loads(p.read_text()) for p in (OUT / "api/local").glob("*.json")]
    check("Actual API success and error status", len(api_records) == 5 and
          sorted(r["http_status"] for r in api_records) == [200, 200, 200, 200, 404] and
          all(r["http_status"] == r["expected_status"] for r in api_records),
          "Four HTTP 200 reads and one deliberate HTTP 404")
    statuses = {"verification_environment": "local", "cloud_verified": False,
                "cloud_omitted_at_user_request": True, "all_checks_passed": all(c["passed"] for c in checks),
                "checks": checks, "remaining_user_edits": ["Replace ABCD group/member identities", "Confirm actual member contributions"]}
    (OUT / "validation_results.json").write_text(json.dumps(statuses, indent=2))
    for c in checks:
        print(("PASS" if c["passed"] else "FAIL") + " " + c["check"])
    if not statuses["all_checks_passed"]:
        raise SystemExit(1)
