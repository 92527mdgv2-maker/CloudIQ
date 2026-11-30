from pathlib import Path
import json

import pandas as pd

from flask import (
    Flask,
    jsonify,
    render_template,
    request,
    Response
)

from plotly.offline import get_plotlyjs


app = Flask(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent
DATA_DIR = PROJECT_ROOT / "data"

REQUIRED_FILES = [
    "cloudiq_processed.csv",
    "cost_forecast.csv",
    "forecast_evaluation.csv",
    "forecast_metrics.json",
    "detected_anomalies.csv",
    "anomaly_metrics.json",
    "optimization_recommendations.csv",
    "optimization_metrics.json"
]


# DATA LOADING FUNCTIONS

def load_csv(filename):

    return pd.read_csv(DATA_DIR / filename)


def load_json(filename):

    with open(DATA_DIR / filename, "r") as file:
        return json.load(file)


def records(frame):

    return json.loads(
        frame.to_json(orient="records")
    )


def spending_by(df, column):

    result = (
        df.groupby(column)["cost_usd"]
        .sum()
        .round(2)
        .reset_index()
    )

    return records(result)


# MAIN APPLICATION PAGE

@app.route("/")
def index():

    template = PROJECT_ROOT / "templates" / "index.html"

    if not template.exists() or not template.read_text().strip():
        return "<h1>CloudIQ Backend Online</h1><p>Dashboard coming next.</p>"

    return render_template("index.html")


# LOCAL PLOTLY JAVASCRIPT

@app.route("/assets/plotly.js")
def plotly_script():

    return Response(
        get_plotlyjs(),
        mimetype="application/javascript"
    )


# SYSTEM HEALTH CHECK

@app.route("/api/health")
def health():

    missing = [
        name for name in REQUIRED_FILES
        if not (DATA_DIR / name).is_file()
    ]

    response = {
        "application": "CloudIQ",
        "version": "1.0.0",
        "status": "healthy" if not missing else "incomplete",
        "data_source": "Synthetic AWS data",
        "missing_files": missing
    }

    return jsonify(response), 200 if not missing else 503


# MAIN DASHBOARD API

@app.route("/api/dashboard")
def dashboard():

    df = load_csv("cloudiq_processed.csv")

    # Available dashboard filters
    filters = {
        "services": sorted(df["service"].unique().tolist()),
        "accounts": sorted(df["account"].unique().tolist()),
        "regions": sorted(df["region"].unique().tolist())
    }

    latest_date = pd.to_datetime(df["date"]).max()

    cutoff = latest_date - pd.Timedelta(days=29)

    # Apply historical analytics filters
    selected = df.copy()

    for column in ["service", "account", "region"]:

        value = request.args.get(column, "All")

        if value != "All":

            if value not in df[column].unique():
                return jsonify({
                    "error": f"Invalid {column} filter"
                }), 400

            selected = selected.loc[
                selected[column] == value
            ]

    # Recent spending
    recent = selected.loc[
        pd.to_datetime(selected["date"]) >= cutoff
    ]

    # Historical spending summaries
    summary = {
        "total_spend_usd": round(
            float(selected["cost_usd"].sum()), 2
        ),
        "monthly_spend_usd": round(
            float(selected["cost_usd"].sum()) / 12, 2
        ),
        "last_30_day_spend_usd": round(
            float(recent["cost_usd"].sum()), 2
        ),
        "total_records": len(selected),
        "total_resources": int(
            selected["resource_id"].nunique()
        ),
        "total_services": int(
            selected["service"].nunique()
        ),
        "total_accounts": int(
            selected["account"].nunique()
        ),
        "total_regions": int(
            selected["region"].nunique()
        ),
        "underutilized_resource_days": int(
            selected["underutilized"].sum()
        ),
        "unattached_storage_days": int(
            selected["unattached_storage"].sum()
        )
    }

    # Daily and monthly spending
    daily = spending_by(selected, "date")
    monthly = spending_by(selected, "year_month")

    # Compute utilization analysis
    compute = selected.loc[
        selected["service"].isin([
            "Amazon EC2",
            "Amazon RDS"
        ])
    ]

    utilization = (
        compute.groupby("service")[
            ["cpu_percent", "memory_percent"]
        ]
        .mean()
        .round(2)
        .reset_index()
    )

    # Load machine learning results
    forecast = load_csv("cost_forecast.csv")
    evaluation = load_csv("forecast_evaluation.csv")

    forecast_metrics = load_json(
        "forecast_metrics.json"
    )

    anomalies = load_csv(
        "detected_anomalies.csv"
    )

    anomaly_metrics = load_json(
        "anomaly_metrics.json"
    )

    recommendations = load_csv(
        "optimization_recommendations.csv"
    )

    optimization_metrics = load_json(
        "optimization_metrics.json"
    )

    # Assemble dashboard response
    response = {
        "application": "CloudIQ",
        "data_source": "Synthetic AWS data",
        "analytics_scope": "Selected filters",
        "model_scope": "All cloud resources",
        "filters": filters,
        "summary": summary,
        "daily_spending": daily,
        "monthly_spending": monthly,
        "spending_by_service": spending_by(
            selected, "service"
        ),
        "spending_by_account": spending_by(
            selected, "account"
        ),
        "spending_by_region": spending_by(
            selected, "region"
        ),
        "utilization": records(utilization),
        "forecast": records(forecast),
        "forecast_evaluation": records(evaluation),
        "forecast_metrics": forecast_metrics,
        "anomalies": records(anomalies),
        "anomaly_metrics": anomaly_metrics,
        "recommendations": records(recommendations),
        "optimization_metrics": optimization_metrics
    }

    return jsonify(response)


# COST FORECAST API

@app.route("/api/forecast")
def forecast_api():

    return jsonify({
        "forecast": records(
            load_csv("cost_forecast.csv")
        ),
        "evaluation": records(
            load_csv("forecast_evaluation.csv")
        ),
        "metrics": load_json(
            "forecast_metrics.json"
        )
    })


# ANOMALY DETECTION API

@app.route("/api/anomalies")
def anomalies_api():

    return jsonify({
        "anomalies": records(
            load_csv("detected_anomalies.csv")
        ),
        "metrics": load_json(
            "anomaly_metrics.json"
        )
    })


# COST OPTIMIZATION API

@app.route("/api/optimization")
def optimization_api():

    return jsonify({
        "recommendations": records(
            load_csv("optimization_recommendations.csv")
        ),
        "metrics": load_json(
            "optimization_metrics.json"
        )
    })


# ERROR HANDLING

@app.errorhandler(FileNotFoundError)
def missing_data(error):

    return jsonify({
        "error": "Required dataset is missing.",
        "message": "Run the CloudIQ analytical scripts first."
    }), 503


# START APPLICATION

# CloudIQ PWA service worker (root scope)
@app.route("/service-worker.js")
def cloudiq_service_worker():
    response = app.send_static_file("pwa/service-worker.js")
    response.mimetype = "application/javascript"
    response.headers["Cache-Control"] = "no-cache"
    response.headers["Service-Worker-Allowed"] = "/"
    return response


if __name__ == "__main__":

    print("=" * 50)
    print("CloudIQ - Intelligent Cloud Cost Optimization")
    print("Starting application...")
    print("Open http://127.0.0.1:5050")
    print("=" * 50)

    app.run(
        host="127.0.0.1",
        port=5050,
        debug=False
    )