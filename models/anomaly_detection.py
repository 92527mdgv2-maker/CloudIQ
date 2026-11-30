from pathlib import Path
import json
import os

import pandas as pd

from sklearn.ensemble import IsolationForest
from sklearn.metrics import (
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(
    os.environ.get("CLOUDIQ_DATA_DIR", PROJECT_ROOT / "data")
)


def evaluate_detection(actual, predicted):

    tn, fp, fn, tp = confusion_matrix(
        actual,
        predicted,
        labels=[0, 1]
    ).ravel()

    return {
        "precision": float(
            precision_score(
                actual, predicted, zero_division=0
            )
        ),
        "recall": float(
            recall_score(
                actual, predicted, zero_division=0
            )
        ),
        "f1_score": float(
            f1_score(
                actual, predicted, zero_division=0
            )
        ),
        "true_positives": int(tp),
        "false_positives": int(fp),
        "false_negatives": int(fn),
        "true_negatives": int(tn)
    }


def detect_anomalies():

    print("Starting CloudIQ anomaly detection...")

    # Load processed billing data
    df = pd.read_csv(
        DATA_DIR / "cloudiq_processed.csv",
        parse_dates=["date"]
    )

    df = df.sort_values(
        ["date", "resource_id"]
    ).reset_index(drop=True)

    # Chronological training and testing split
    cutoff = df["date"].max() - pd.Timedelta(
        days=29
    )

    train_mask = df["date"] < cutoff
    test_mask = df["date"] >= cutoff

    if not train_mask.any() or not test_mask.any():
        raise ValueError(
            "Insufficient historical billing data."
        )

    # Learn typical resource costs
    normal_costs = (
        df.loc[train_mask]
        .groupby("resource_id")["cost_usd"]
        .median()
    )

    df["expected_cost_usd"] = (
        df["resource_id"].map(normal_costs)
    )

    if df["expected_cost_usd"].isna().any():
        raise ValueError(
            "Resource missing from training data."
        )

    if (df["expected_cost_usd"] <= 0).any():
        raise ValueError(
            "Expected costs must be positive."
        )

    # Normalize resource costs
    df["cost_ratio"] = (
        df["cost_usd"] / df["expected_cost_usd"]
    )

    features = ["cost_ratio"]

    # Initialize Isolation Forest
    model = IsolationForest(
        n_estimators=200,
        contamination=0.01,
        random_state=42,
        n_jobs=-1
    )

    # Train the machine learning model
    model.fit(
        df.loc[train_mask, features]
    )

    # Generate predictions
    predictions = model.predict(df[features])

    df["anomaly_score"] = (
        -model.decision_function(df[features])
    ).round(6)

    # Identify unusually high billing charges
    df["is_anomaly"] = (
        (predictions == -1)
        & (df["cost_ratio"] > 1)
    ).astype(int)

    # Calculate estimated excess spending
    df["excess_cost_usd"] = (
        df["cost_usd"] - df["expected_cost_usd"]
    ).clip(lower=0).round(2)

    df["expected_cost_usd"] = (
        df["expected_cost_usd"].round(2)
    )

    df["cost_increase_percent"] = (
        (df["cost_ratio"] - 1) * 100
    ).round(2)

    # Identify training and testing records
    df["evaluation_period"] = "Training"

    df.loc[
        test_mask, "evaluation_period"
    ] = "Testing"

    # Rule-based baseline
    baseline = (
        df["cost_ratio"] >= 1.5
    ).astype(int)

    # Load known synthetic anomalies
    # Used for evaluation only
    known = pd.read_csv(
        DATA_DIR / "billing_anomalies.csv",
        parse_dates=["date"]
    )

    keys = ["date", "resource_id"]

    known_index = pd.MultiIndex.from_frame(
        known[keys]
    )

    billing_index = pd.MultiIndex.from_frame(
        df[keys]
    )

    actual = pd.Series(
        billing_index.isin(known_index).astype(int),
        index=df.index
    )

    # Evaluate Isolation Forest
    model_metrics = evaluate_detection(
        actual.loc[test_mask],
        df.loc[test_mask, "is_anomaly"]
    )

    # Evaluate rule-based baseline
    baseline_metrics = evaluate_detection(
        actual.loc[test_mask],
        baseline.loc[test_mask]
    )

    # Extract detected anomalies
    detected = df.loc[
        df["is_anomaly"] == 1
    ].copy()

    detected = detected.sort_values(
        "excess_cost_usd",
        ascending=False
    )

    # Select dashboard output columns
    output_columns = [
        "date",
        "resource_id",
        "account",
        "region",
        "service",
        "cost_usd",
        "expected_cost_usd",
        "excess_cost_usd",
        "cost_ratio",
        "cost_increase_percent",
        "anomaly_score",
        "evaluation_period"
    ]

    # Export detected anomalies
    detected[output_columns].to_csv(
        DATA_DIR / "detected_anomalies.csv",
        index=False
    )

    # Export complete anomaly scores
    df.to_csv(
        DATA_DIR / "anomaly_scores.csv",
        index=False
    )

    # Calculate financial impact
    excess_cost = float(
        detected["excess_cost_usd"].sum()
    )

    # Store machine learning metrics
    metrics = {
        "model": "Isolation Forest",
        "training_records": int(train_mask.sum()),
        "testing_records": int(test_mask.sum()),
        "known_testing_anomalies": int(
            actual.loc[test_mask].sum()
        ),
        "detected_anomalies": len(detected),
        "estimated_excess_cost_usd": round(
            excess_cost, 2
        ),
        "model_metrics": model_metrics,
        "baseline_metrics": baseline_metrics
    }

    # Export evaluation results
    with open(
        DATA_DIR / "anomaly_metrics.json",
        "w"
    ) as file:

        json.dump(metrics, file, indent=4)

    # Display results
    print("\nCLOUDIQ ANOMALY DETECTION")
    print("=" * 45)

    print(
        f"Training records: "
        f"{train_mask.sum():,}"
    )

    print(
        f"Testing records: "
        f"{test_mask.sum():,}"
    )

    print(
        f"Detected anomalies: {len(detected):,}"
    )

    print(
        f"Estimated excess spending: "
        f"${excess_cost:,.2f}"
    )

    print("\nMODEL PERFORMANCE (TEST DATA)")
    print("-" * 45)

    print(
        f"Precision: "
        f"{model_metrics['precision']:.2%}"
    )

    print(
        f"Recall: "
        f"{model_metrics['recall']:.2%}"
    )

    print(
        f"F1 Score: "
        f"{model_metrics['f1_score']:.4f}"
    )

    print(
        f"True positives: "
        f"{model_metrics['true_positives']}"
    )

    print(
        f"False positives: "
        f"{model_metrics['false_positives']}"
    )

    print(
        f"False negatives: "
        f"{model_metrics['false_negatives']}"
    )

    print(
        f"True negatives: "
        f"{model_metrics['true_negatives']}"
    )

    print("\nRULE-BASED BASELINE")
    print("-" * 45)

    print(
        f"Precision: "
        f"{baseline_metrics['precision']:.2%}"
    )

    print(
        f"Recall: "
        f"{baseline_metrics['recall']:.2%}"
    )

    print(
        f"F1 Score: "
        f"{baseline_metrics['f1_score']:.4f}"
    )

    print(
        "\nAnomaly detection completed successfully!"
    )

    return detected, metrics


if __name__ == "__main__":
    detect_anomalies()