from pathlib import Path
from collections.abc import Mapping
import json
import os
import shutil
import subprocess
import sys
import tempfile


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"

PIPELINE_STEPS = (
    "scripts/generate_data.py",
    "scripts/preprocess.py",
    "models/forecasting.py",
    "models/anomaly_detection.py",
    "models/optimization.py",
)

EXPECTED_OUTPUTS = (
    "aws_billing.csv",
    "resource_utilization.csv",
    "billing_anomalies.csv",
    "generation_config.json",
    "cloudiq_processed.csv",
    "cost_forecast.csv",
    "forecast_evaluation.csv",
    "forecast_metrics.json",
    "detected_anomalies.csv",
    "anomaly_scores.csv",
    "anomaly_metrics.json",
    "optimization_recommendations.csv",
    "optimization_metrics.json",
)

BASELINE_OUTPUTS = tuple(
    name
    for name in EXPECTED_OUTPUTS
    if name != "generation_config.json"
)


def run_pipeline(
    resource_counts: Mapping[str, int] | None = None,
    project_root: Path = PROJECT_ROOT,
    seed: int | None = None,
) -> int:
    data_dir = project_root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(
        prefix=".cloudiq-pipeline-",
        dir=project_root,
    ) as temporary_dir:
        staged_data_dir = Path(temporary_dir) / "data"
        staged_data_dir.mkdir()

        environment = os.environ.copy()
        environment["CLOUDIQ_DATA_DIR"] = str(staged_data_dir)
        environment.pop("CLOUDIQ_RESOURCE_COUNTS", None)
        environment.pop("CLOUDIQ_RANDOM_SEED", None)
        if resource_counts is not None:
            environment["CLOUDIQ_RESOURCE_COUNTS"] = json.dumps(
                dict(resource_counts)
            )
        if seed is not None:
            environment["CLOUDIQ_RANDOM_SEED"] = str(seed)

        for script in PIPELINE_STEPS:
            print(f"\n==> Running {script}", flush=True)

            try:
                subprocess.run(
                    [sys.executable, str(project_root / script)],
                    cwd=project_root,
                    env=environment,
                    check=True,
                )
            except subprocess.CalledProcessError as error:
                print(
                    f"Pipeline stopped: {script} exited with "
                    f"status {error.returncode}. Existing data was not replaced.",
                    file=sys.stderr,
                )
                return error.returncode if error.returncode > 0 else 1

        missing_outputs = [
            name
            for name in EXPECTED_OUTPUTS
            if not (staged_data_dir / name).is_file()
        ]
        if missing_outputs:
            print(
                "Pipeline stopped: expected output files were not created: "
                + ", ".join(missing_outputs),
                file=sys.stderr,
            )
            return 1

        for existing_file in data_dir.iterdir():
            if existing_file.is_file() or existing_file.is_symlink():
                existing_file.unlink()

        for name in EXPECTED_OUTPUTS:
            os.replace(staged_data_dir / name, data_dir / name)

    print("\nCloudIQ data pipeline completed successfully.")
    return 0


def restore_baseline(project_root: Path = PROJECT_ROOT) -> int:
    data_dir = project_root / "data"
    baseline_dir = data_dir / "baseline"
    missing_outputs = [
        name
        for name in BASELINE_OUTPUTS
        if not (baseline_dir / name).is_file()
    ]
    if missing_outputs:
        print(
            "Baseline restore stopped: expected files are missing: "
            + ", ".join(missing_outputs),
            file=sys.stderr,
        )
        return 1

    with tempfile.TemporaryDirectory(
        prefix=".cloudiq-baseline-",
        dir=project_root,
    ) as temporary_dir:
        staged_data_dir = Path(temporary_dir) / "data"
        staged_data_dir.mkdir()
        for name in BASELINE_OUTPUTS:
            shutil.copy2(baseline_dir / name, staged_data_dir / name)

        for existing_file in data_dir.iterdir():
            if existing_file.is_file() or existing_file.is_symlink():
                existing_file.unlink()

        for name in BASELINE_OUTPUTS:
            os.replace(staged_data_dir / name, data_dir / name)

    print("Original CloudIQ sample dataset restored.")
    return 0


if __name__ == "__main__":
    raise SystemExit(run_pipeline())
