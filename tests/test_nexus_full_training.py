from pathlib import Path

import pytest

from klod.nexus.full_training import FullTrainingConfig, estimate_full_parameter_memory_gib


def test_full_training_config_rejects_sub_hour_window():
    config = FullTrainingConfig(
        model_id="Qwen/Qwen3.5-4B-Base",
        dataset_path=Path("missing.jsonl"),
        output_dir=Path("outputs"),
        cycle_seconds=30,
    )
    with pytest.raises(ValueError, match="at least 60"):
        config.validate()


def test_full_training_config_requires_dataset():
    config = FullTrainingConfig(
        model_id="Qwen/Qwen3.5-4B-Base",
        dataset_path=Path("missing.jsonl"),
        output_dir=Path("outputs"),
    )
    with pytest.raises(FileNotFoundError):
        config.validate()


def test_memory_estimate_for_four_billion_parameters():
    estimate = estimate_full_parameter_memory_gib(4_000_000_000)
    assert estimate > 40
    assert estimate < 100


def test_memory_estimate_rejects_invalid_parameter_count():
    with pytest.raises(ValueError):
        estimate_full_parameter_memory_gib(0)



def test_full_training_config_rejects_invalid_parameter_tolerance(tmp_path):
    config = FullTrainingConfig(
        model_id="Qwen/Qwen3.5-4B-Base",
        dataset_path=tmp_path / "dataset.jsonl",
        output_dir=tmp_path / "output",
        parameter_tolerance=1.0,
    )
    with pytest.raises(ValueError, match="parameter_tolerance"):
        config.validate()



def test_memory_estimate_accounts_for_fsdp_sharding():
    single = estimate_full_parameter_memory_gib(4_000_000_000)
    dual = estimate_full_parameter_memory_gib(4_000_000_000, shard_factor=2)
    assert single == 56.71 or single == 56.72 or single == 56.70
    assert dual < single
