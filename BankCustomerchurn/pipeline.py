"""Small, repeatable data pipeline; also runs without Prefect."""
import json
import logging
import hashlib
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen

import project_env  # Set project-local cache paths before importing libraries.
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.metrics import balanced_accuracy_score, classification_report, accuracy_score, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import MinMaxScaler, OneHotEncoder
from sklearn.tree import DecisionTreeClassifier

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "outputs"
SOURCE = "https://raw.githubusercontent.com/IBM/telco-customer-churn-on-icp4d/master/data/Telco-Customer-Churn.csv"
NUMERIC = ["tenure", "MonthlyCharges", "TotalCharges"]
LOG = logging.getLogger(__name__)


def ingest():
    path = ROOT / "data" / "Telco-Customer-Churn.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        with urlopen(SOURCE, timeout=60) as response:
            path.write_bytes(response.read())
    df = pd.read_csv(path)
    required = {"customerID", "Churn", "Contract", *NUMERIC}
    if not required.issubset(df.columns) or df.empty:
        raise ValueError("Dataset is empty or required columns are missing")
    if not df["Churn"].isin(["Yes", "No"]).all():
        raise ValueError("Unexpected churn labels")
    LOG.info("Ingested %s rows and %s columns", *df.shape)
    OUT.mkdir(exist_ok=True)
    (OUT / "dataset_provenance.json").write_text(json.dumps({
        "source": SOURCE, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "bytes": path.stat().st_size, "rows": len(df), "columns": list(df.columns),
    }, indent=2))
    return df


def clean(df):
    OUT.mkdir(exist_ok=True)
    df = df.copy()
    df.dtypes.astype(str).to_csv(OUT / "types_before.csv")
    df["TotalCharges"] = pd.to_numeric(df["TotalCharges"], errors="coerce")
    missing = df.isna().sum()
    missing.to_csv(OUT / "missing_before.csv")
    duplicates = int(df["customerID"].duplicated().sum())
    df = df.drop_duplicates("customerID").copy()
    # Preserve un-imputed values for the model's train/test-safe preprocessing.
    model_source = df.copy()
    df[NUMERIC] = df[NUMERIC].fillna(df[NUMERIC].median())
    df["TenureGroup"] = pd.cut(
        df["tenure"], bins=[-1, 12, 24, 48, float("inf")],
        labels=["0-12", "13-24", "25-48", "49+"],
    )
    df.to_csv(OUT / "cleaned.csv", index=False)
    df.describe(include="all").to_csv(OUT / "summary_statistics.csv")
    df.dtypes.astype(str).to_csv(OUT / "types_after.csv")
    df.isna().sum().to_csv(OUT / "missing_after.csv")
    normalized = df.copy()
    normalized[NUMERIC] = MinMaxScaler().fit_transform(df[NUMERIC])
    normalized.to_csv(OUT / "normalized.csv", index=False)
    encoded = pd.get_dummies(normalized.drop(columns=["customerID", "Churn"]),
                             columns=[c for c in normalized.columns
                                      if c not in NUMERIC + ["customerID", "Churn"]], dtype=int)
    encoded.head(10).to_csv(OUT / "encoding_preview.csv", index=False)
    (OUT / "transformation_summary.json").write_text(json.dumps({
        "imputation": "Median of observed values for EDA; model fits medians on training split only",
        "total_charges_eda_median": float(df.TotalCharges.median()),
        "normalization": "MinMaxScaler: (x - min) / (max - min)",
        "normalized_minima": normalized[NUMERIC].min().to_dict(),
        "normalized_maxima": normalized[NUMERIC].max().to_dict(),
        "encoded_feature_count": len(encoded.columns),
        "bin_boundaries_months": [0, 12, 24, 48, "49+"],
    }, indent=2))
    LOG.info("Missing numeric cells before imputation: %s; duplicate IDs: %s",
             int(missing[NUMERIC].sum()), duplicates)
    return df, model_source, missing, duplicates


def save_chart(name):
    plt.tight_layout()
    plt.savefig(OUT / f"{name}.png", dpi=140, metadata={"Software": None})
    plt.close()


def analyse(df):
    plt.figure(figsize=(7, 4))
    df["Churn"].value_counts().plot.bar(rot=0, color=["steelblue", "coral"])
    plt.title("Customer churn counts")
    plt.ylabel("Customers")
    save_chart("01_churn_counts")
    plt.figure(figsize=(7, 4))
    df["MonthlyCharges"].plot.hist(bins=25, color="steelblue")
    plt.xlabel("Monthly charges (dataset units)")
    plt.title("Distribution of monthly charges")
    save_chart("02_monthly_charges")
    for column, name in [("Contract", "03_contract_churn"),
                         ("TenureGroup", "04_tenure_churn")]:
        rates = df.assign(churn_flag=df["Churn"].eq("Yes")).groupby(
            column, observed=False)["churn_flag"].mean().mul(100)
        rates.to_csv(OUT / f"{name}.csv")
        plt.figure(figsize=(7, 4))
        rates.plot.bar(rot=0, color="steelblue")
        plt.ylabel("Churn rate (%)")
        plt.title(f"Churn rate by {column}")
        save_chart(name)
    plt.figure(figsize=(7, 4))
    for label in ["No", "Yes"]:
        rows = df[df["Churn"].eq(label)]
        plt.scatter(rows["tenure"], rows["MonthlyCharges"], s=5, alpha=.2, label=label)
    plt.xlabel("Tenure (months)")
    plt.ylabel("Monthly charges (dataset units)")
    plt.title("Tenure and monthly charges by churn")
    plt.legend(title="Churn", markerscale=3)
    save_chart("05_tenure_charges")
    corr = df[NUMERIC].assign(Churn=df["Churn"].eq("Yes").astype(int)).corr()
    corr.to_csv(OUT / "correlations.csv")
    fig, ax = plt.subplots(figsize=(7, 5))
    heatmap = ax.imshow(corr, vmin=-1, vmax=1, cmap="coolwarm")
    ax.set_xticks(range(len(corr)), corr.columns, rotation=25, ha="right")
    ax.set_yticks(range(len(corr)), corr.index)
    for i in range(len(corr)):
        for j in range(len(corr)):
            ax.text(j, i, f"{corr.iloc[i, j]:.2f}", ha="center", va="center")
    fig.colorbar(heatmap, ax=ax, label="Pearson correlation")
    plt.title("Numeric correlations (Churn: Yes=1)")
    save_chart("06_correlations")
    LOG.info("Generated six EDA charts and correlation/group summary CSVs")


def feature_importance(df):
    x = df.drop(columns=["customerID", "Churn"])
    y = df["Churn"].eq("Yes").astype(int)
    categorical = [c for c in x.columns if c not in NUMERIC]
    prep = ColumnTransformer([
        ("numeric", Pipeline([("impute", SimpleImputer(strategy="median")),
                              ("scale", MinMaxScaler())]), NUMERIC),
        ("categorical", Pipeline([("impute", SimpleImputer(strategy="most_frequent")),
                                  ("encode", OneHotEncoder(handle_unknown="ignore"))]), categorical),
    ])
    model = Pipeline([("prepare", prep), ("tree", DecisionTreeClassifier(
        max_depth=5, min_samples_leaf=30, class_weight="balanced", random_state=42))])
    x_train, x_test, y_train, y_test = train_test_split(
        x, y, test_size=.2, stratify=y, random_state=42)
    model.fit(x_train, y_train)
    predicted = model.predict(x_test)
    score = balanced_accuracy_score(y_test, predicted)
    result = permutation_importance(model, x_test, y_test, scoring="balanced_accuracy",
                                    n_repeats=3, random_state=42)
    importance = pd.Series(result.importances_mean, index=x.columns).sort_values()
    importance.to_csv(OUT / "feature_importance.csv")
    (OUT / "model_evaluation.json").write_text(json.dumps({
        "balanced_accuracy": score,
        "accuracy": float(accuracy_score(y_test, predicted)),
        "majority_baseline_accuracy": float(accuracy_score(y_test, [0] * len(y_test))),
        "majority_baseline_balanced_accuracy": .5,
        "confusion_matrix_labels_No_Yes": confusion_matrix(y_test, predicted).tolist(),
        "training_rows": len(x_train), "test_rows": len(x_test),
        "classification_report": classification_report(y_test, predicted, output_dict=True),
        "method": "Held-out permutation importance; 80/20 stratified split",
    }, indent=2))
    plt.figure(figsize=(8, 5))
    importance.tail(10).plot.barh(color="steelblue")
    plt.xlabel("Mean decrease in held-out balanced accuracy")
    plt.title("Top 10 feature importances (associations, not causes)")
    save_chart("07_feature_importance")
    LOG.info("Model test balanced accuracy: %.3f; importance chart saved", score)
    return float(score)


def run_pipeline():
    started = time.perf_counter()
    df, model_source, missing, duplicates = clean(ingest())
    analyse(df)
    score = feature_importance(model_source)
    summary = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "rows": len(df), "source_columns": len(model_source.columns),
        "missing_numeric_cells_before": int(missing[NUMERIC].sum()),
        "missing_cells_after": int(df.isna().sum().sum()),
        "duplicate_customer_ids_removed": duplicates,
        "churn_rate_percent": round(float(df["Churn"].eq("Yes").mean() * 100), 2),
        "test_balanced_accuracy": round(score, 4),
        "duration_seconds": round(time.perf_counter() - started, 2),
    }
    (OUT / "run_summary.json").write_text(json.dumps(summary, indent=2))
    LOG.info("Completed: %s", summary)
    return summary


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    run_pipeline()
