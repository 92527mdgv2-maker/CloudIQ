import pytest
from app import app


@pytest.fixture
def client():
    app.config["TESTING"] = True

    with app.test_client() as client:
        yield client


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

    assert response.status_code == 200
    assert data["summary"]["total_records"] == 36500
    assert data["summary"]["total_resources"] == 100
    assert data["summary"]["total_spend_usd"] > 0


def test_service_filter(client):
    response = client.get(
        "/api/dashboard?service=Amazon%20EC2"
    )

    data = response.get_json()

    assert response.status_code == 200
    assert data["summary"]["total_services"] == 1
    assert data["summary"]["total_records"] == 10950
    assert data["spending_by_service"][0]["service"] == "Amazon EC2"


def test_invalid_filter(client):
    response = client.get(
        "/api/dashboard?service=InvalidService"
    )

    assert response.status_code == 400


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