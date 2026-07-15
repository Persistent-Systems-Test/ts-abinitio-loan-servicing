"""Unit tests for JobConfig, including batch_date validation (SQL-injection guard)."""

from __future__ import annotations

import pytest

from loan_pipeline.config import JobConfig, validate_batch_date


def test_valid_batch_date_accepted():
    assert validate_batch_date("2024-06-30") == "2024-06-30"


@pytest.mark.parametrize(
    "bad",
    [
        "2024-06-30' OR '1'='1",
        "2024/06/30",
        "20240630",
        "2024-13-01",  # invalid month
        "2024-02-30",  # invalid calendar date
        "",
        "not-a-date",
        "2024-6-3",
    ],
)
def test_invalid_batch_date_rejected(bad):
    with pytest.raises(ValueError):
        validate_batch_date(bad)


def test_job_config_rejects_injection_batch_date():
    with pytest.raises(ValueError):
        JobConfig(batch_date="2024-06-30'; DROP TABLE LOAN_ACCOUNT;--")


def test_snapshot_path_mirrors_pset_define():
    config = JobConfig(batch_date="2024-06-30", staging_root="/data/staging")
    assert config.loan_account_snapshot_path == "/data/staging/loan_account/2024-06-30"


def test_from_dict_requires_batch_date():
    with pytest.raises(ValueError):
        JobConfig.from_dict({"source_type": "sample"})
