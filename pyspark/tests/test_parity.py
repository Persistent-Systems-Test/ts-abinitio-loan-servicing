"""Value-for-value parity test: PySpark job vs. the Ab Initio graph logic.

Runs the migrated job against the checked-in ``data/sample`` inputs and asserts
the output matches expected values field-for-field, with special attention to:

* decimal precision/scale fidelity,
* the zeroed accumulators,
* the literal ``"SNAPSHOT"`` balance_status, and
* the absence of dimension columns.
"""

from __future__ import annotations

import datetime
from decimal import Decimal

from conftest import SAMPLE_DIR

from loan_pipeline.config import JobConfig, SampleConfig
from loan_pipeline.extract_loan_accounts import read_source, run
from loan_pipeline.schemas import (
    DIMENSION_COLUMNS,
    LOAN_ACCOUNT_SNAPSHOT_SCHEMA,
)
from loan_pipeline.transform import reformat_account_snapshot


def _sample_config(batch_date="2024-06-30", staging_root="/tmp") -> JobConfig:
    return JobConfig(
        batch_date=batch_date,
        source_type="sample",
        staging_root=staging_root,
        sample=SampleConfig(
            loan_account_path=str(SAMPLE_DIR / "loan_account.dat"),
            borrower_path=str(SAMPLE_DIR / "borrower.dat"),
            loan_product_path=str(SAMPLE_DIR / "loan_product.dat"),
        ),
    )


# Expected snapshot rows, derived by hand from the sample .dat files.
EXPECTED_ROWS = [
    {
        "loan_id": Decimal("10001"),
        "borrower_id": Decimal("501"),
        "product_id": Decimal("10"),
        "branch_id": Decimal("7"),
        "original_principal": Decimal("250000.00"),
        "annual_interest_rate": Decimal("0.05250"),
        "term_months": Decimal("360"),
        "origination_date": datetime.date(2020, 1, 15),
        "account_status": "OPEN",
        "snapshot_date": datetime.date(2024, 6, 30),
        "cumulative_principal_paid": Decimal("0.00"),
        "cumulative_interest_paid": Decimal("0.00"),
        "written_off_amount": Decimal("0.00"),
        "balance_status": "SNAPSHOT",
    },
    {
        "loan_id": Decimal("10002"),
        "borrower_id": Decimal("502"),
        "product_id": Decimal("20"),
        "branch_id": Decimal("8"),
        "original_principal": Decimal("180000.00"),
        "annual_interest_rate": Decimal("0.04750"),
        "term_months": Decimal("240"),
        "origination_date": datetime.date(2021, 3, 10),
        "account_status": "OPEN",
        "snapshot_date": datetime.date(2024, 6, 30),
        "cumulative_principal_paid": Decimal("0.00"),
        "cumulative_interest_paid": Decimal("0.00"),
        "written_off_amount": Decimal("0.00"),
        "balance_status": "SNAPSHOT",
    },
    {
        "loan_id": Decimal("10003"),
        "borrower_id": Decimal("503"),
        "product_id": Decimal("10"),
        "branch_id": Decimal("7"),
        "original_principal": Decimal("320000.00"),
        "annual_interest_rate": Decimal("0.06125"),
        "term_months": Decimal("360"),
        "origination_date": datetime.date(2019, 9, 1),
        "account_status": "OPEN",
        "snapshot_date": datetime.date(2024, 6, 30),
        "cumulative_principal_paid": Decimal("0.00"),
        "cumulative_interest_paid": Decimal("0.00"),
        "written_off_amount": Decimal("0.00"),
        "balance_status": "SNAPSHOT",
    },
]


def _snapshot_df(spark):
    config = _sample_config()
    extracted = read_source(spark, config)
    return reformat_account_snapshot(extracted)


def _name_type_pairs(schema):
    # Nullability is not part of the Ab Initio DML contract and is not preserved
    # across a Parquet round-trip, so parity is asserted on (name, dataType).
    return [(f.name, f.dataType) for f in schema.fields]


def test_output_schema_matches_snapshot_dml(spark):
    df = _snapshot_df(spark)
    assert _name_type_pairs(df.schema) == _name_type_pairs(LOAN_ACCOUNT_SNAPSHOT_SCHEMA)


def test_dimension_columns_are_absent(spark):
    df = _snapshot_df(spark)
    for col in DIMENSION_COLUMNS:
        assert col not in df.columns


def test_values_match_field_for_field(spark):
    df = _snapshot_df(spark)
    rows = sorted(
        (r.asDict() for r in df.collect()), key=lambda r: r["loan_id"]
    )
    expected = sorted(EXPECTED_ROWS, key=lambda r: r["loan_id"])
    assert len(rows) == len(expected)
    for actual, want in zip(rows, expected):
        assert actual == want


def test_decimal_precision_and_scale_preserved(spark):
    df = _snapshot_df(spark)
    types = {f.name: f.dataType.simpleString() for f in df.schema.fields}
    assert types["original_principal"] == "decimal(15,2)"
    assert types["annual_interest_rate"] == "decimal(7,5)"
    assert types["term_months"] == "decimal(4,0)"
    assert types["loan_id"] == "decimal(10,0)"
    assert types["cumulative_principal_paid"] == "decimal(15,2)"
    assert types["cumulative_interest_paid"] == "decimal(15,2)"
    assert types["written_off_amount"] == "decimal(15,2)"


def test_accumulators_zeroed_and_status_literal(spark):
    df = _snapshot_df(spark)
    for r in df.collect():
        assert r["cumulative_principal_paid"] == Decimal("0.00")
        assert r["cumulative_interest_paid"] == Decimal("0.00")
        assert r["written_off_amount"] == Decimal("0.00")
        assert r["balance_status"] == "SNAPSHOT"


def test_extract_applies_where_filters(spark):
    """Only OPEN/DELINQUENT rows on the batch date survive the WHERE clause."""
    config = _sample_config()
    extracted = read_source(spark, config)
    # sanity: sample data has 3 qualifying rows
    assert extracted.count() == 3
    assert set(
        r["account_status"] for r in extracted.select("account_status").collect()
    ) <= {"OPEN", "DELINQUENT"}


def test_run_writes_snapshot(spark, tmp_path):
    config = _sample_config(staging_root=str(tmp_path))
    out_path = run(config, spark=spark)
    assert out_path.endswith("loan_account/2024-06-30")
    result = spark.read.parquet(out_path)
    assert result.count() == 3
    assert _name_type_pairs(result.schema) == _name_type_pairs(
        LOAN_ACCOUNT_SNAPSHOT_SCHEMA
    )
