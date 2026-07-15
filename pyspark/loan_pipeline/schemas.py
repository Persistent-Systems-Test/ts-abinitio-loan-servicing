"""Spark schemas translated from the Ab Initio DML record formats.

Fixed-point money and rate fields use :class:`DecimalType` (never
``DoubleType``/floats) so the fixed precision/scale of the source DML is
preserved exactly.

Ab Initio DML -> Spark type mapping used here:

===========================  ==========================
Ab Initio DML                Spark type
===========================  ==========================
``decimal("10")``            ``DecimalType(10, 0)``
``decimal("15.2")``          ``DecimalType(15, 2)``
``decimal("7.5")``           ``DecimalType(7, 5)``
``decimal("4")``             ``DecimalType(4, 0)``
``date(<delim>)``            ``DateType``
``string(<delim>)``          ``StringType``
===========================  ==========================
"""

from __future__ import annotations

from pyspark.sql.types import (
    DateType,
    DecimalType,
    StringType,
    StructField,
    StructType,
)

# ---------------------------------------------------------------------------
# Reformat input: dml/loan_account.dml (the *true* REFORMAT input; see README
# for the INPUT_TABLE-vs-REFORMAT DML labeling inconsistency).
# ---------------------------------------------------------------------------
LOAN_ACCOUNT_SCHEMA = StructType(
    [
        StructField("loan_id", DecimalType(10, 0), nullable=False),
        StructField("borrower_id", DecimalType(10, 0), nullable=False),
        StructField("product_id", DecimalType(10, 0), nullable=False),
        StructField("branch_id", DecimalType(10, 0), nullable=False),
        StructField("original_principal", DecimalType(15, 2), nullable=True),
        StructField("annual_interest_rate", DecimalType(7, 5), nullable=True),
        StructField("term_months", DecimalType(4, 0), nullable=True),
        StructField("origination_date", DateType(), nullable=True),
        StructField("account_status", StringType(), nullable=True),
        StructField("snapshot_date", DateType(), nullable=True),
    ]
)

# ---------------------------------------------------------------------------
# Reformat output: dml/loan_account_snapshot.dml (14 fields).
# First ten fields mirror the input 1:1; the last four are seeded literals.
# ---------------------------------------------------------------------------
LOAN_ACCOUNT_SNAPSHOT_SCHEMA = StructType(
    [
        StructField("loan_id", DecimalType(10, 0), nullable=False),
        StructField("borrower_id", DecimalType(10, 0), nullable=False),
        StructField("product_id", DecimalType(10, 0), nullable=False),
        StructField("branch_id", DecimalType(10, 0), nullable=False),
        StructField("original_principal", DecimalType(15, 2), nullable=True),
        StructField("annual_interest_rate", DecimalType(7, 5), nullable=True),
        StructField("term_months", DecimalType(4, 0), nullable=True),
        StructField("origination_date", DateType(), nullable=True),
        StructField("account_status", StringType(), nullable=True),
        StructField("snapshot_date", DateType(), nullable=True),
        StructField("cumulative_principal_paid", DecimalType(15, 2), nullable=False),
        StructField("cumulative_interest_paid", DecimalType(15, 2), nullable=False),
        StructField("written_off_amount", DecimalType(15, 2), nullable=False),
        StructField("balance_status", StringType(), nullable=False),
    ]
)

# ---------------------------------------------------------------------------
# Dimension source schemas, used only by the sample-file input path to
# reproduce the SQL join (dml/borrower.dml, dml/loan_product.dml).
# ---------------------------------------------------------------------------
BORROWER_SCHEMA = StructType(
    [
        StructField("borrower_id", DecimalType(10, 0), nullable=False),
        StructField("borrower_name", StringType(), nullable=True),
        StructField("postal_code", StringType(), nullable=True),
        StructField("risk_segment", StringType(), nullable=True),
        StructField("borrower_since", DateType(), nullable=True),
    ]
)

LOAN_PRODUCT_SCHEMA = StructType(
    [
        StructField("product_id", DecimalType(10, 0), nullable=False),
        StructField("product_code", StringType(), nullable=True),
        StructField("product_name", StringType(), nullable=True),
        StructField("default_interest_rate", DecimalType(7, 5), nullable=True),
        StructField("product_category", StringType(), nullable=True),
    ]
)

# The columns the Oracle SQL projects, in order. The reformat consumes only the
# ten base LOAN_ACCOUNT columns; the six dimension columns are dropped by the
# REFORMAT and re-sourced downstream in enrich_dimensions.
SQL_PROJECTION_COLUMNS = [
    "loan_id",
    "borrower_id",
    "product_id",
    "branch_id",
    "original_principal",
    "annual_interest_rate",
    "term_months",
    "origination_date",
    "account_status",
    "snapshot_date",
    "borrower_name",
    "postal_code",
    "risk_segment",
    "product_code",
    "product_name",
    "default_interest_rate",
]

# The four dimension columns dropped by the REFORMAT (BORROWER_NAME, POSTAL_CODE,
# RISK_SEGMENT, PRODUCT_CODE, PRODUCT_NAME, DEFAULT_INTEREST_RATE).
DIMENSION_COLUMNS = [
    "borrower_name",
    "postal_code",
    "risk_segment",
    "product_code",
    "product_name",
    "default_interest_rate",
]

# The ten base fields passed through 1:1 by the XFR.
BASE_PASSTHROUGH_COLUMNS = [
    "loan_id",
    "borrower_id",
    "product_id",
    "branch_id",
    "original_principal",
    "annual_interest_rate",
    "term_months",
    "origination_date",
    "account_status",
    "snapshot_date",
]
