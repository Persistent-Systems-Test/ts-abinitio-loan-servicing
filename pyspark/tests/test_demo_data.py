"""Parity + coverage tests against the broader ``pyspark/data/demo`` dataset.

The demo dataset exercises the SQL join and both WHERE filters across many
scenarios (see ``pyspark/data/demo/README.md``): DELINQUENT inclusion, several
excluded statuses, alternate snapshot dates, inner-join drops for missing
borrower/product, and decimal edge cases (min ``.50`` and max
``9999999999999.99`` principals).
"""

from __future__ import annotations

import datetime
from decimal import Decimal

import pytest
from conftest import DEMO_DIR

from loan_pipeline.config import JobConfig, SampleConfig
from loan_pipeline.extract_loan_accounts import read_source, run
from loan_pipeline.schemas import DIMENSION_COLUMNS, LOAN_ACCOUNT_SNAPSHOT_SCHEMA
from loan_pipeline.transform import reformat_account_snapshot


def _demo_config(batch_date="2024-06-30", staging_root="/tmp") -> JobConfig:
    return JobConfig(
        batch_date=batch_date,
        source_type="sample",
        staging_root=staging_root,
        sample=SampleConfig(
            loan_account_path=str(DEMO_DIR / "loan_account.dat"),
            borrower_path=str(DEMO_DIR / "borrower.dat"),
            loan_product_path=str(DEMO_DIR / "loan_product.dat"),
        ),
    )


def _snapshot(spark, batch_date="2024-06-30"):
    config = _demo_config(batch_date=batch_date)
    return reformat_account_snapshot(read_source(spark, config))


def _rows_by_loan_id(df):
    return {int(r["loan_id"]): r.asDict() for r in df.collect()}


def test_surviving_loan_ids_for_batch_date(spark):
    rows = _rows_by_loan_id(_snapshot(spark))
    assert set(rows) == {10001, 10002, 10003, 10004, 10007}


def test_delinquent_status_is_included(spark):
    rows = _rows_by_loan_id(_snapshot(spark))
    assert rows[10002]["account_status"] == "DELINQUENT"
    assert rows[10004]["account_status"] == "DELINQUENT"


@pytest.mark.parametrize("loan_id", [10005, 10008, 10009])
def test_non_qualifying_statuses_are_excluded(spark, loan_id):
    # CLOSED / PAID_OFF / WRITTEN_OFF rows on the batch date are filtered out.
    rows = _rows_by_loan_id(_snapshot(spark))
    assert loan_id not in rows


@pytest.mark.parametrize("loan_id", [10006, 10010])
def test_other_snapshot_dates_excluded_on_batch_date(spark, loan_id):
    rows = _rows_by_loan_id(_snapshot(spark))
    assert loan_id not in rows


def test_alternate_batch_dates_select_their_own_rows(spark):
    assert set(_rows_by_loan_id(_snapshot(spark, "2024-05-31"))) == {10006}
    assert set(_rows_by_loan_id(_snapshot(spark, "2024-07-31"))) == {10010}


@pytest.mark.parametrize("loan_id", [10011, 10012])
def test_inner_join_drops_missing_dimensions(spark, loan_id):
    # 10011 references absent borrower 507; 10012 references absent product 99.
    rows = _rows_by_loan_id(_snapshot(spark))
    assert loan_id not in rows


def test_max_principal_decimal_precision_preserved(spark):
    rows = _rows_by_loan_id(_snapshot(spark))
    assert rows[10007]["original_principal"] == Decimal("9999999999999.99")


def test_fractional_principal_scale_preserved(spark):
    rows = _rows_by_loan_id(_snapshot(spark))
    assert rows[10004]["original_principal"] == Decimal("15000.50")
    assert rows[10004]["annual_interest_rate"] == Decimal("0.09990")


def test_all_rows_have_zeroed_accumulators_and_snapshot_literal(spark):
    rows = _rows_by_loan_id(_snapshot(spark))
    for row in rows.values():
        assert row["cumulative_principal_paid"] == Decimal("0.00")
        assert row["cumulative_interest_paid"] == Decimal("0.00")
        assert row["written_off_amount"] == Decimal("0.00")
        assert row["balance_status"] == "SNAPSHOT"


def test_dimension_columns_absent_in_demo_output(spark):
    df = _snapshot(spark)
    for col in DIMENSION_COLUMNS:
        assert col not in df.columns


def test_origination_dates_parse_as_dates(spark):
    rows = _rows_by_loan_id(_snapshot(spark))
    assert rows[10001]["origination_date"] == datetime.date(2020, 1, 15)
    assert rows[10007]["snapshot_date"] == datetime.date(2024, 6, 30)


def test_run_writes_demo_snapshot(spark, tmp_path):
    config = _demo_config(staging_root=str(tmp_path))
    out_path = run(config, spark=spark)
    result = spark.read.parquet(out_path)
    assert result.count() == 5
    got = [(f.name, f.dataType) for f in result.schema.fields]
    want = [(f.name, f.dataType) for f in LOAN_ACCOUNT_SNAPSHOT_SCHEMA.fields]
    assert got == want
