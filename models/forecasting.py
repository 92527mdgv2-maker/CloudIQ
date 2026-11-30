from pathlib import Path
import json
import os

import numpy as np
import pandas as pd

from sklearn.linear_model import LinearRegression

from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(
    os.environ.get("CLOUDIQ_DATA_DIR", PROJECT_ROOT / "data")
)


def make_features(dates, start):

    dates = pd.DatetimeIndex(dates)

    t = (dates - start).days.to_numpy(
        dtype=float
    )

    weekend = (
        dates.day_of_week >= 5
    ).astype(int)

    # Capture growth and seasonal patterns
    return np.column_stack([
        t,
        weekend,
        np.sin(2 * np.pi * t / 7),
        np.cos(2 * np.pi * t / 7),
        np.sin(2 * np.pi * t / 30),
        np.cos(2 * np.pi * t / 30)
    ])


def evaluate(actual, predicted):

    return {
        "mae": float(
            mean_absolute_error(actual, predicted)
        ),
        "rmse": float(
            np.sqrt(
                mean_squared_error(actual, predicted)
            )
        ),
        "r2": float(
            r2_score(actual, predicted)
        )
    }


def train_forecast():

    print("Starting CloudIQ forecasting engine...")

    # Load processed billing data
    df = pd.read_csv(
        DATA_DIR / "cloudiq_processed.csv",
        parse_dates=["date"]
    )

    # Aggregate spending by day
    daily = (
        df.groupby("date")["cost_usd"]
        .sum()
        .sort_index()
    )

    expected_dates = pd.date_range(
        daily.index.min(),
        daily.index.max(),
        freq="D"
    )

    if not daily.index.equals(expected_dates):
        raise ValueError("Missing daily billing data.")

    if len(daily) < 90:
        raise ValueError(
            "Insufficient historical data."
        )

    start = daily.index[0]

    # Chronological train/test split
    train = daily.iloc[:-30]
    test = daily.iloc[-30:]

    X_train = make_features(
        train.index, start
    )

    X_test = make_features(
        test.index, start
    )

    y_train = train.to_numpy()
    y_test = test.to_numpy()

    # Baseline: repeat the last observed week
    baseline_predictions = np.resize(
        train.iloc[-7:].to_numpy(),
        len(test)
    )

    # Train machine learning model
    model = LinearRegression()

    model.fit(X_train, y_train)

    predictions = np.maximum(
        0, model.predict(X_test)
    )

    # Evaluate model and baseline
    model_metrics = evaluate(
        y_test, predictions
    )

    baseline_metrics = evaluate(
        y_test, baseline_predictions
    )

    metrics = {
        "model": "Seasonal Linear Regression",
        "training_days": len(train),
        "testing_days": len(test),
        "forecast_days": 30,
        "model_metrics": model_metrics,
        "baseline_metrics": baseline_metrics
    }

    # Export historical test results
    evaluation = pd.DataFrame({
        "date": test.index,
        "actual_cost_usd": y_test,
        "predicted_cost_usd": predictions.round(2),
        "baseline_cost_usd":
            baseline_predictions.round(2)
    })

    evaluation.to_csv(
        DATA_DIR / "forecast_evaluation.csv",
        index=False
    )

    # Retrain using all available history
    model.fit(
        make_features(daily.index, start),
        daily.to_numpy()
    )

    # Generate future dates
    future_dates = pd.date_range(
        daily.index[-1] + pd.Timedelta(days=1),
        periods=30,
        freq="D"
    )

    future_features = make_features(
        future_dates, start
    )

    future_predictions = np.maximum(
        0, model.predict(future_features)
    )

    forecast = pd.DataFrame({
        "date": future_dates,
        "predicted_cost_usd":
            future_predictions.round(2)
    })

    forecast.to_csv(
        DATA_DIR / "cost_forecast.csv",
        index=False
    )

    total_forecast = float(
        forecast["predicted_cost_usd"].sum()
    )

    metrics["forecast_total_usd"] = round(
        total_forecast, 2
    )

    # Compare upcoming spending to prior 30 days
    previous_spend = float(
        daily.iloc[-30:].sum()
    )

    change = (
        (total_forecast - previous_spend)
        / previous_spend * 100
    )

    metrics["previous_30_day_spend"] = round(
        previous_spend, 2
    )

    metrics["forecast_change_percent"] = round(
        change, 2
    )

    # Export model performance metrics
    with open(
        DATA_DIR / "forecast_metrics.json",
        "w"
    ) as file:

        json.dump(metrics, file, indent=4)

    # Display model results
    print("\nCLOUDIQ COST FORECASTING")
    print("=" * 45)

    print(f"Training days: {len(train)}")
    print(f"Testing days: {len(test)}")

    print("\nMODEL PERFORMANCE")

    print(
        f"MAE: ${model_metrics['mae']:,.2f}"
    )

    print(
        f"RMSE: ${model_metrics['rmse']:,.2f}"
    )

    print(
        f"R2 Score: {model_metrics['r2']:.4f}"
    )

    print("\nBASELINE PERFORMANCE")

    print(
        f"MAE: ${baseline_metrics['mae']:,.2f}"
    )

    print(
        f"RMSE: ${baseline_metrics['rmse']:,.2f}"
    )

    print("\n30-DAY COST FORECAST")

    print(
        f"Previous 30 days: ${previous_spend:,.2f}"
    )

    print(
        f"Predicted spend: ${total_forecast:,.2f}"
    )

    print(f"Expected change: {change:+.2f}%")

    print("\nForecasting completed successfully!")

    return forecast, metrics


if __name__ == "__main__":

    train_forecast()