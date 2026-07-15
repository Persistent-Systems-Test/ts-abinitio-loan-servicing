"""Pure, unit-testable reformat transform.

Reproduces ``xfr/extract_loan_accounts.xfr`` exactly:

* pass through the ten base fields 1:1, and
* seed four new fields with constants::

    out.cumulative_principal_paid :: 0
    out.cumulative_interest_paid  :: 0
    out.written_off_amount        :: 0
    out.balance_status            :: "SNAPSHOT"

All dimension columns projected by the Oracle SQL (BORROWER_NAME, POSTAL_CODE,
RISK_SEGMENT, PRODUCT_CODE, PRODUCT_NAME, DEFAULT_INTEREST_RATE) are dropped;
they are re-sourced downstream in ``enrich_dimensions`` and must NOT be carried
through here.
"""

from __future__ import annotations

from decimal import Decimal

from pyspark.sql import DataFrame
from pyspark.sql import functions as F
from pyspark.sql.types import DecimalType

from .schemas import BASE_PASSTHROUGH_COLUMNS, LOAN_ACCOUNT_SNAPSHOT_SCHEMA

BALANCE_STATUS_LITERAL = "SNAPSHOT"

_ZERO_MONEY_TYPE = DecimalType(15, 2)


def reformat_account_snapshot(df: DataFrame) -> DataFrame:
    """Apply the REFORMAT transform to the joined/extract DataFrame.

    The input may carry dimension columns (from the SQL join); they are dropped.
    The output columns follow the ``loan_account_snapshot.dml`` field order.
    """
    zero = F.lit(Decimal("0.00")).cast(_ZERO_MONEY_TYPE)

    projected = df.select(
        *[F.col(name) for name in BASE_PASSTHROUGH_COLUMNS],
        zero.alias("cumulative_principal_paid"),
        zero.alias("cumulative_interest_paid"),
        zero.alias("written_off_amount"),
        F.lit(BALANCE_STATUS_LITERAL).alias("balance_status"),
    )

    # Enforce the exact output DML types/order.
    output_fields = [
        F.col(field.name).cast(field.dataType).alias(field.name)
        for field in LOAN_ACCOUNT_SNAPSHOT_SCHEMA.fields
    ]
    return projected.select(*output_fields)
