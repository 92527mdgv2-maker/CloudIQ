import json
from pathlib import Path
import subprocess

import pandas as pd

from scripts import run_pipeline
from scripts.generate_data import (
    DEFAULT_RESOURCE_COUNTS,
    generate_datasets,
)


def test_pipeline_runs_steps_in_order_and_publishes_outputs(
    tmp_path, monkeypatch
):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    stale_file = data_dir / "stale.csv"
    stale_file.write_text("stale")
    baseline_dir = data_dir / "baseline"
    baseline_dir.mkdir()
    baseline_marker = baseline_dir / "aws_billing.csv"
    baseline_marker.write_text("baseline")

    calls = []
    resource_counts = {
        service: 0
        for service in DEFAULT_RESOURCE_COUNTS
    }
    resource_counts["Amazon EC2"] = 1

    def fake_run(command, *, cwd, env, check):
        script = Path(command[1]).relative_to(cwd).as_posix()
        calls.append(script)
        if script == run_pipeline.PIPELINE_STEPS[0]:
            assert json.loads(env["CLOUDIQ_RESOURCE_COUNTS"]) == resource_counts
        if len(calls) == len(run_pipeline.PIPELINE_STEPS):
            staged_data_dir = Path(env["CLOUDIQ_DATA_DIR"])
            for name in run_pipeline.EXPECTED_OUTPUTS:
                (staged_data_dir / name).write_text("generated")

    monkeypatch.setattr(run_pipeline.subprocess, "run", fake_run)

    result = run_pipeline.run_pipeline(
        resource_counts=resource_counts,
        project_root=tmp_path,
    )

    assert result == 0
    assert calls == list(run_pipeline.PIPELINE_STEPS)
    assert all(
        (tmp_path / "data" / name).read_text() == "generated"
        for name in run_pipeline.EXPECTED_OUTPUTS
    )
    assert not stale_file.exists()
    assert baseline_marker.read_text() == "baseline"


def test_pipeline_stops_on_failure_and_preserves_existing_data(
    tmp_path, monkeypatch
):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    existing_output = data_dir / "aws_billing.csv"
    existing_output.write_text("existing")

    calls = []

    def fake_run(command, *, cwd, env, check):
        script = Path(command[1]).relative_to(cwd).as_posix()
        calls.append(script)
        if script == run_pipeline.PIPELINE_STEPS[1]:
            raise subprocess.CalledProcessError(2, command)

    monkeypatch.setattr(run_pipeline.subprocess, "run", fake_run)

    result = run_pipeline.run_pipeline(project_root=tmp_path)

    assert result == 2
    assert calls == list(run_pipeline.PIPELINE_STEPS[:2])
    assert existing_output.read_text() == "existing"
    assert set(path.name for path in data_dir.iterdir()) == {
        "aws_billing.csv"
    }


def test_restore_baseline_replaces_active_outputs(tmp_path):
    data_dir = tmp_path / "data"
    baseline_dir = data_dir / "baseline"
    baseline_dir.mkdir(parents=True)

    for name in run_pipeline.BASELINE_OUTPUTS:
        (baseline_dir / name).write_text("baseline")
    for name in run_pipeline.EXPECTED_OUTPUTS:
        (data_dir / name).write_text("generated")
    stale_file = data_dir / "stale.csv"
    stale_file.write_text("stale")

    result = run_pipeline.restore_baseline(project_root=tmp_path)

    assert result == 0
    assert all(
        (data_dir / name).read_text() == "baseline"
        for name in run_pipeline.BASELINE_OUTPUTS
    )
    assert not (data_dir / "generation_config.json").exists()
    assert not stale_file.exists()
    assert baseline_dir.is_dir()


def test_restore_baseline_preserves_active_data_when_snapshot_is_incomplete(
    tmp_path,
):
    data_dir = tmp_path / "data"
    baseline_dir = data_dir / "baseline"
    baseline_dir.mkdir(parents=True)
    active_file = data_dir / "aws_billing.csv"
    active_file.write_text("active")

    result = run_pipeline.restore_baseline(project_root=tmp_path)

    assert result == 1
    assert active_file.read_text() == "active"


def test_generator_creates_only_selected_services(tmp_path):
    resource_counts = {
        service: 0
        for service in DEFAULT_RESOURCE_COUNTS
    }
    resource_counts["Amazon EC2"] = 2

    generate_datasets(tmp_path, resource_counts, seed=17)

    billing = pd.read_csv(tmp_path / "aws_billing.csv")
    assert len(billing) == 365 * 2
    assert billing["service"].unique().tolist() == ["Amazon EC2"]
    assert billing["resource_id"].nunique() == 2
    assert json.loads(
        (tmp_path / "generation_config.json").read_text()
    ) == {"resource_counts": resource_counts, "seed": 17}


def test_generator_changes_values_for_new_seed(tmp_path):
    resource_counts = {
        service: 0
        for service in DEFAULT_RESOURCE_COUNTS
    }
    resource_counts["Amazon EC2"] = 1
    first_dir = tmp_path / "first"
    second_dir = tmp_path / "second"

    generate_datasets(first_dir, resource_counts, seed=42)
    generate_datasets(second_dir, resource_counts, seed=43)

    first = pd.read_csv(first_dir / "aws_billing.csv")
    second = pd.read_csv(second_dir / "aws_billing.csv")
    assert not first.equals(second)
