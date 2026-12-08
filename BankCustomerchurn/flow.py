"""Prefect wrapper: run once or serve a deployment every two minutes."""
import argparse
import project_env  # Configure Prefect home before importing Prefect.
from prefect import flow, task
from prefect.artifacts import create_table_artifact
from prefect.cache_policies import NO_CACHE
from pipeline import ingest, clean, analyse, feature_importance
import pipeline
import json
import time
from datetime import datetime, timezone


@flow(name="telco-churn-analysis", log_prints=True)
def churn_flow():
    started = time.perf_counter()
    raw = task(name="ingest-data", retries=2, retry_delay_seconds=5, cache_policy=NO_CACHE)(ingest)()
    print(f"Ingestion completed: {len(raw)} rows, {len(raw.columns)} columns; original CSV preserved.")
    df, model_source, missing, duplicates = task(name="clean-and-transform", cache_policy=NO_CACHE)(clean)(raw)
    print(f"Preprocessing completed: {int(missing[pipeline.NUMERIC].sum())} numeric missing cells imputed; {duplicates} duplicate IDs removed; normalization and encoding exported.")
    task(name="exploratory-analysis", cache_policy=NO_CACHE)(analyse)(df)
    print("EDA completed: six charts, numeric correlations and categorical churn summaries saved.")
    score = task(name="assess-feature-importance", cache_policy=NO_CACHE)(feature_importance)(model_source)
    print(f"Feature importance completed: held-out balanced accuracy {score:.4f}; seventh chart saved.")
    summary = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "rows": len(df), "source_columns": len(model_source.columns),
        "missing_numeric_cells_before": int(missing[pipeline.NUMERIC].sum()),
        "missing_cells_after": int(df.isna().sum().sum()),
        "duplicate_customer_ids_removed": duplicates,
        "churn_rate_percent": round(float(df.Churn.eq("Yes").mean() * 100), 2),
        "test_balanced_accuracy": round(score, 4),
        "duration_seconds": round(time.perf_counter() - started, 2),
    }
    (pipeline.OUT / "run_summary.json").write_text(json.dumps(summary, indent=2))
    create_table_artifact(key="telco-run-summary", table=[summary],
                          description="Latest dataset quality, churn and run metrics")
    print(summary)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--serve", action="store_true")
    args = parser.parse_args()
    if args.serve:
        churn_flow.serve(name="telco-every-two-minutes", interval=120, limit=1)
    else:
        churn_flow()
