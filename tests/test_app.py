import json
from pathlib import Path
import time

import pandas as pd
import pytest
import app as app_module
from app import app
from scripts.generate_data import DEFAULT_RESOURCE_COUNTS


@pytest.fixture
def client():
    app.config["TESTING"] = True

    with app.test_client() as client:
        yield client


def load_processed_data():
    return pd.read_csv(
        Path(app_module.DATA_DIR) / "cloudiq_processed.csv"
    )


def test_local_startup_generates_data_before_serving(monkeypatch):
    events = []

    monkeypatch.setattr(
        app_module,
        "run_pipeline",
        lambda: events.append("pipeline") or 0
    )
    monkeypatch.setattr(
        app,
        "run",
        lambda **kwargs: events.append("server")
    )

    app_module.run_local_app()

    assert events == ["pipeline", "server"]


def test_local_startup_does_not_serve_if_pipeline_fails(monkeypatch):
    monkeypatch.setattr(app_module, "run_pipeline", lambda: 1)
    monkeypatch.setattr(
        app,
        "run",
        lambda **kwargs: pytest.fail("Server started after pipeline failure")
    )

    with pytest.raises(SystemExit) as error:
        app_module.run_local_app()

    assert error.value.code == 1


def test_homepage(client):
    response = client.get("/")

    assert response.status_code == 200
    assert b"CloudIQ" in response.data


def test_health_check(client):
    response = client.get("/api/health")
    data = response.get_json()

    assert response.status_code == 200
    assert data["status"] == "healthy"
    assert data["missing_files"] == []


def test_dashboard(client):
    response = client.get("/api/dashboard")
    data = response.get_json()
    processed_data = load_processed_data()

    assert response.status_code == 200
    assert data["summary"]["total_records"] == len(processed_data)
    assert data["summary"]["total_resources"] == (
        processed_data["resource_id"].nunique()
    )
    assert data["summary"]["total_spend_usd"] > 0


def test_service_filter(client):
    response = client.get(
        "/api/dashboard?service=Amazon%20EC2"
    )

    data = response.get_json()
    ec2_data = load_processed_data()
    ec2_data = ec2_data.loc[ec2_data["service"] == "Amazon EC2"]

    assert response.status_code == 200
    assert data["summary"]["total_services"] == 1
    assert data["summary"]["total_records"] == len(ec2_data)
    assert data["spending_by_service"][0]["service"] == "Amazon EC2"


def test_invalid_filter(client):
    response = client.get(
        "/api/dashboard?service=InvalidService"
    )

    assert response.status_code == 400


def test_generation_options(client):
    response = client.get("/api/generation-options")
    data = response.get_json()
    expected_counts = DEFAULT_RESOURCE_COUNTS.copy()
    config_path = Path(app_module.DATA_DIR) / "generation_config.json"
    if config_path.is_file():
        expected_counts = json.loads(
            config_path.read_text()
        )["resource_counts"]

    assert response.status_code == 200
    assert data["max_total_resources"] == 250
    assert {
        service["name"]: service["default_count"]
        for service in data["services"]
    } == expected_counts


def test_generation_options_use_current_generation_config(
    client, monkeypatch, tmp_path
):
    resource_counts = {
        service: 0
        for service in DEFAULT_RESOURCE_COUNTS
    }
    resource_counts["Amazon EC2"] = 2
    (tmp_path / "generation_config.json").write_text(
        json.dumps({
            "resource_counts": resource_counts,
            "seed": 123,
        })
    )
    monkeypatch.setattr(app_module, "DATA_DIR", tmp_path)

    response = client.get("/api/generation-options")
    data = response.get_json()

    assert response.status_code == 200
    assert data["random_seed"] == 123
    assert {
        service["name"]: service["default_count"]
        for service in data["services"]
    } == resource_counts


def test_reset_data_restores_baseline(client, monkeypatch):
    monkeypatch.setattr(app_module, "restore_baseline", lambda: 0)

    response = client.post("/api/reset-data")

    assert response.status_code == 200
    assert response.get_json() == {"status": "reset"}


def test_reset_data_reports_restore_failure(client, monkeypatch):
    monkeypatch.setattr(app_module, "restore_baseline", lambda: 1)

    response = client.post("/api/reset-data")

    assert response.status_code == 503
    assert "Could not restore" in response.get_json()["error"]


def test_generate_data_passes_valid_resource_counts(client, monkeypatch):
    resource_counts = {
        service: 0
        for service in DEFAULT_RESOURCE_COUNTS
    }
    resource_counts["Amazon EC2"] = 1
    received = {}

    monkeypatch.setattr(app_module.secrets, "randbits", lambda bits: 123)

    def fake_run_pipeline(counts, *, seed):
        received["counts"] = counts
        received["seed"] = seed
        return 0

    monkeypatch.setattr(app_module, "run_pipeline", fake_run_pipeline)

    response = client.post(
        "/api/generate",
        json={"resource_counts": resource_counts},
    )

    assert response.status_code == 200
    assert received == {"counts": resource_counts, "seed": 123}
    assert response.get_json()["resource_count"] == 1
    assert response.get_json()["services"] == ["Amazon EC2"]
    assert response.get_json()["seed"] == 123


def test_generate_data_rejects_resource_limit(client, monkeypatch):
    resource_counts = DEFAULT_RESOURCE_COUNTS.copy()
    resource_counts["Amazon EC2"] = 250

    monkeypatch.setattr(
        app_module,
        "run_pipeline",
        lambda counts, **kwargs: pytest.fail(
            "Pipeline ran with invalid counts"
        )
    )

    response = client.post(
        "/api/generate",
        json={"resource_counts": resource_counts},
    )

    assert response.status_code == 400
    assert "cannot exceed 250" in response.get_json()["error"]


def test_generate_data_rejects_concurrent_run(client, monkeypatch):
    resource_counts = DEFAULT_RESOURCE_COUNTS.copy()
    app_module.generation_lock.acquire()
    try:
        response = client.post(
            "/api/generate",
            json={"resource_counts": resource_counts},
        )
    finally:
        app_module.generation_lock.release()

    assert response.status_code == 409
    assert "already in progress" in response.get_json()["error"]


def test_generate_data_enforces_cooldown(client, monkeypatch):
    monkeypatch.setattr(
        app_module,
        "last_generation_started",
        time.monotonic(),
    )
    monkeypatch.setattr(
        app_module,
        "run_pipeline",
        lambda counts, **kwargs: pytest.fail("Pipeline ran during cooldown")
    )

    response = client.post(
        "/api/generate",
        json={"resource_counts": DEFAULT_RESOURCE_COUNTS},
    )

    assert response.status_code == 429
    assert int(response.headers["Retry-After"]) > 0


def test_forecast(client):
    response = client.get("/api/forecast")
    data = response.get_json()

    assert response.status_code == 200
    assert len(data["forecast"]) == 30
    assert data["metrics"]["forecast_total_usd"] > 0

    for row in data["forecast"]:
        assert row["predicted_cost_usd"] >= 0


def test_anomaly_detection(client):
    response = client.get("/api/anomalies")
    data = response.get_json()

    assert response.status_code == 200

    assert len(data["anomalies"]) == data[
        "metrics"
    ]["detected_anomalies"]

    metrics = data["metrics"]["model_metrics"]

    assert 0 <= metrics["precision"] <= 1
    assert 0 <= metrics["recall"] <= 1
    assert 0 <= metrics["f1_score"] <= 1


def test_optimization(client):
    response = client.get("/api/optimization")
    data = response.get_json()

    assert response.status_code == 200

    metrics = data["metrics"]

    monthly = metrics["estimated_monthly_savings_usd"]
    annual = metrics["estimated_annual_savings_usd"]
    baseline = metrics["monthly_baseline_cost_usd"]
    optimized = metrics["optimized_monthly_cost_usd"]

    assert monthly >= 0
    assert monthly <= baseline
    assert annual == pytest.approx(monthly * 12)
    assert optimized == pytest.approx(
        baseline - monthly,
        abs=0.02
    )


def test_stylesheet(client):
    response = client.get("/static/css/style.css")

    assert response.status_code == 200
    assert len(response.data) > 0


def test_javascript(client):
    response = client.get("/static/js/dashboard.js")

    assert response.status_code == 200
    assert len(response.data) > 0


def test_plotly_library(client):
    response = client.get("/assets/plotly.js")

    assert response.status_code == 200
    assert len(response.data) > 0