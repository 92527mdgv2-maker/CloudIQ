from pathlib import Path
from collections.abc import Mapping
import json
import os

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(
    os.environ.get("CLOUDIQ_DATA_DIR", PROJECT_ROOT / "data")
)

SERVICE_BASE_COSTS = {
    "Amazon EC2": 18.0,
    "Amazon RDS": 24.0,
    "Amazon S3": 8.0,
    "AWS Lambda": 5.0,
    "Amazon EBS": 6.0,
    "Amazon CloudWatch": 4.0,
    "NAT Gateway": 9.0,
    "Amazon DynamoDB": 7.0,
}

DEFAULT_RESOURCE_COUNTS = {
    "Amazon EC2": 30,
    "Amazon RDS": 15,
    "Amazon S3": 15,
    "AWS Lambda": 10,
    "Amazon EBS": 12,
    "Amazon CloudWatch": 6,
    "NAT Gateway": 6,
    "Amazon DynamoDB": 6,
}

MAX_TOTAL_RESOURCES = 250
DEFAULT_RANDOM_SEED = 42


def normalize_resource_counts(
    resource_counts: Mapping[str, object] | None = None,
) -> dict[str, int]:
    if resource_counts is None:
        return DEFAULT_RESOURCE_COUNTS.copy()

    if not isinstance(resource_counts, Mapping):
        raise ValueError("Resource counts must be a JSON object.")

    if set(resource_counts) != set(DEFAULT_RESOURCE_COUNTS):
        raise ValueError(
            "Provide a resource count for each supported AWS service."
        )

    normalized = {}
    for service in DEFAULT_RESOURCE_COUNTS:
        count = resource_counts[service]
        if type(count) is not int or count < 0:
            raise ValueError(
                f"{service} resource count must be a non-negative integer."
            )
        normalized[service] = count

    total = sum(normalized.values())
    if total < 1:
        raise ValueError("Select at least one cloud resource to generate.")
    if total > MAX_TOTAL_RESOURCES:
        raise ValueError(
            f"Total resource count cannot exceed {MAX_TOTAL_RESOURCES}."
        )

    return normalized


def generate_datasets(
    output_dir: Path,
    resource_counts: Mapping[str, object] | None = None,
    seed: int = DEFAULT_RANDOM_SEED,
):
    resource_counts = normalize_resource_counts(resource_counts)
    rng = np.random.default_rng(seed)

    dates = pd.date_range(
        "2025-11-01",
        "2026-10-31",
        freq="D"
    )

    services = {
        service: (resource_counts[service], base_cost)
        for service, base_cost in SERVICE_BASE_COSTS.items()
        if resource_counts[service] > 0
    }

    regions = [
        "us-east-1",
        "us-east-2",
        "us-west-2",
        "eu-west-1",
        "ap-southeast-1"
    ]

    accounts = [
        "Production",
        "Development",
        "Testing",
        "Analytics"
    ]

    billing = []
    utilization = []
    anomalies = []

    resource_number = 0

    for service, (count, base_cost) in services.items():

        for _ in range(count):

            resource_number += 1
            resource_id = f"cloud-{resource_number:04d}"

            region = str(rng.choice(regions))
            account = str(rng.choice(accounts))

            rate = base_cost * rng.uniform(0.65, 1.45)

            compute = service in (
                "Amazon EC2",
                "Amazon RDS"
            )

            low_utilization = (
                compute and rng.random() < 0.25
            )

            attached = (
                bool(rng.random() > 0.25)
                if service == "Amazon EBS"
                else None
            )

            for day, date in enumerate(dates):

                # Simulate growth and seasonal behavior
                trend = 1 + 0.0008 * day

                weekly = (
                    1.10 if date.day_of_week < 5 else 0.85
                )

                seasonal = (
                    1 + 0.10 *
                    np.sin(2 * np.pi * day / 30)
                )

                usage = max(
                    0.1,
                    trend * weekly * seasonal *
                    rng.normal(1, 0.08)
                )

                # Simulate daily billing costs
                if compute or service == "Amazon EBS":
                    normal_cost = rate * (
                        0.85 + 0.15 * usage
                    )
                else:
                    normal_cost = rate * usage

                # Introduce unexpected billing spikes
                spike = rng.random() < 0.007

                cost = (
                    normal_cost * rng.uniform(2.0, 4.5)
                    if spike
                    else normal_cost
                )

                key = {
                    "date": date.strftime("%Y-%m-%d"),
                    "resource_id": resource_id
                }

                billing.append({
                    **key,
                    "account": account,
                    "region": region,
                    "service": service,
                    "cost_usd": round(float(cost), 2)
                })

                # Simulate resource utilization
                cpu = memory = None

                if compute:

                    cpu = round(float(np.clip(
                        rng.normal(
                            9 if low_utilization else 52,
                            5 if low_utilization else 12
                        ) * usage,
                        0, 100
                    )), 2)

                    memory = round(float(np.clip(
                        rng.normal(
                            18 if low_utilization else 60,
                            7 if low_utilization else 10
                        ) * usage,
                        0, 100
                    )), 2)

                utilization.append({
                    **key,
                    "cpu_percent": cpu,
                    "memory_percent": memory,
                    "ebs_attached": attached
                })

                # Store known anomalies for ML evaluation
                if spike:

                    anomalies.append({
                        **key,
                        "normal_cost_usd": round(
                            float(normal_cost), 2
                        ),
                        "actual_cost_usd": round(
                            float(cost), 2
                        )
                    })

    # Export datasets
    output_dir.mkdir(parents=True, exist_ok=True)

    datasets = [
        ("aws_billing.csv", billing),
        ("resource_utilization.csv", utilization),
        ("billing_anomalies.csv", anomalies)
    ]

    for filename, records in datasets:

        frame = pd.DataFrame(records)

        frame.to_csv(
            output_dir / filename,
            index=False
        )

        print(f"{filename}: {len(frame):,} rows")

    with open(output_dir / "generation_config.json", "w") as file:
        json.dump(
            {"resource_counts": resource_counts, "seed": seed},
            file,
            indent=2,
        )

    print("Dataset generation complete!")


if __name__ == "__main__":

    raw_resource_counts = os.environ.get("CLOUDIQ_RESOURCE_COUNTS")
    resource_counts = (
        json.loads(raw_resource_counts)
        if raw_resource_counts is not None
        else None
    )
    seed = int(os.environ.get(
        "CLOUDIQ_RANDOM_SEED",
        str(DEFAULT_RANDOM_SEED),
    ))
    generate_datasets(DATA_DIR, resource_counts, seed)