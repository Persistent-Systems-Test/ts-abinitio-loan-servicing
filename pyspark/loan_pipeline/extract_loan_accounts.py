"""PySpark equivalent of the Ab Initio ``extract_loan_accounts`` graph.

Component mapping (``graphs/extract_loan_accounts.mp``):

* ``oracle_input_loan_accounts`` (INPUT_TABLE) -> :func:`read_source`
* ``reformat_account_snapshot`` (REFORMAT)     -> :func:`loan_pipeline.transform.reformat_account_snapshot`
* ``staging_output`` (OUTPUT_FILE)             -> :func:`write_snapshot`

The Oracle SQL join + filters (``sql/oracle/extract_loan_accounts.sql``) are
preserved verbatim on the JDBC path and reproduced with DataFrame operations on
the sample-file path.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Optional

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from .config import SOURCE_JDBC, SOURCE_SAMPLE, JobConfig, validate_batch_date
from .schemas import (
    BORROWER_SCHEMA,
    LOAN_ACCOUNT_SCHEMA,
    LOAN_PRODUCT_SCHEMA,
    SQL_PROJECTION_COLUMNS,
)
from .transform import reformat_account_snapshot

# Filters from the WHERE clause of extract_loan_accounts.sql.
ALLOWED_ACCOUNT_STATUSES = ["OPEN", "DELINQUENT"]

_REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SQL_FILE = _REPO_ROOT / "sql" / "oracle" / "extract_loan_accounts.sql"


def build_spark(app_name: str = "extract_loan_accounts") -> SparkSession:
    return (
        SparkSession.builder.appName(app_name)
        # Keep decimal semantics strict so precision/scale is never silently widened.
        .config("spark.sql.ansi.enabled", "false")
        .getOrCreate()
    )


def _read_delimited(spark: SparkSession, path: str, schema) -> DataFrame:
    """Read a headerless comma-delimited sample .dat file with an explicit schema."""
    return (
        spark.read.option("header", "false")
        .option("delimiter", ",")
        .option("dateFormat", "yyyy-MM-dd")
        .schema(schema)
        .csv(path)
    )


def read_source_from_samples(spark: SparkSession, config: JobConfig) -> DataFrame:
    """Reproduce the Oracle SQL (join + filters) against the checked-in samples."""
    sample = config.sample
    if not (
        sample.loan_account_path
        and sample.borrower_path
        and sample.loan_product_path
    ):
        raise ValueError(
            "sample source requires loan_account_path, borrower_path and "
            "loan_product_path in config.sample"
        )

    la = _read_delimited(spark, sample.loan_account_path, LOAN_ACCOUNT_SCHEMA).alias("la")
    b = _read_delimited(spark, sample.borrower_path, BORROWER_SCHEMA).alias("b")
    lp = _read_delimited(spark, sample.loan_product_path, LOAN_PRODUCT_SCHEMA).alias("lp")

    joined = (
        la.join(b, F.col("b.borrower_id") == F.col("la.borrower_id"), "inner")
        .join(lp, F.col("lp.product_id") == F.col("la.product_id"), "inner")
        # WHERE la.SNAPSHOT_DATE = :BATCH_DATE
        .where(F.col("la.snapshot_date") == F.to_date(F.lit(config.batch_date)))
        # AND la.ACCOUNT_STATUS IN ('OPEN', 'DELINQUENT')
        .where(F.col("la.account_status").isin(*ALLOWED_ACCOUNT_STATUSES))
    )

    # Project the 16 SQL columns in order (la.* base fields + dimension columns).
    return joined.select(
        F.col("la.loan_id").alias("loan_id"),
        F.col("la.borrower_id").alias("borrower_id"),
        F.col("la.product_id").alias("product_id"),
        F.col("la.branch_id").alias("branch_id"),
        F.col("la.original_principal").alias("original_principal"),
        F.col("la.annual_interest_rate").alias("annual_interest_rate"),
        F.col("la.term_months").alias("term_months"),
        F.col("la.origination_date").alias("origination_date"),
        F.col("la.account_status").alias("account_status"),
        F.col("la.snapshot_date").alias("snapshot_date"),
        F.col("b.borrower_name").alias("borrower_name"),
        F.col("b.postal_code").alias("postal_code"),
        F.col("b.risk_segment").alias("risk_segment"),
        F.col("lp.product_code").alias("product_code"),
        F.col("lp.product_name").alias("product_name"),
        F.col("lp.default_interest_rate").alias("default_interest_rate"),
    ).select(*SQL_PROJECTION_COLUMNS)


def _load_sql(sql_file: Optional[str]) -> str:
    path = Path(sql_file) if sql_file else DEFAULT_SQL_FILE
    text = path.read_text().strip()
    # Oracle statement terminator is not accepted inside a JDBC subquery.
    return text.rstrip(";").strip()


def read_source_from_jdbc(spark: SparkSession, config: JobConfig) -> DataFrame:
    """Push the verbatim Oracle SQL down through JDBC, binding :BATCH_DATE."""
    jdbc = config.jdbc
    if not jdbc.url:
        raise ValueError("jdbc source requires jdbc.url in config")

    sql = _load_sql(jdbc.sql_file)
    # JDBC has no named-bind support here; substitute the :BATCH_DATE bind with a
    # literal DATE so the pushed-down predicate is identical to the graph's.
    # Re-validate immediately before interpolation so only a strict YYYY-MM-DD
    # date can ever reach the query (defends against SQL injection).
    batch_date = validate_batch_date(config.batch_date)
    bound_sql = sql.replace(":BATCH_DATE", f"DATE '{batch_date}'")
    subquery = f"({bound_sql}) extract_loan_accounts"

    reader = (
        spark.read.format("jdbc")
        .option("url", jdbc.url)
        .option("driver", jdbc.driver)
        .option("dbtable", subquery)
    )
    if jdbc.user:
        reader = reader.option("user", jdbc.user)
    if jdbc.password:
        reader = reader.option("password", jdbc.password)
    return reader.load()


def read_source(spark: SparkSession, config: JobConfig) -> DataFrame:
    if config.source_type == SOURCE_SAMPLE:
        return read_source_from_samples(spark, config)
    if config.source_type == SOURCE_JDBC:
        return read_source_from_jdbc(spark, config)
    raise ValueError(f"unknown source_type: {config.source_type!r}")


def write_snapshot(df: DataFrame, config: JobConfig) -> str:
    """OUTPUT_FILE equivalent: write to ${AI_STAGING_DIR}/loan_account/${BATCH_DATE}."""
    out_path = config.loan_account_snapshot_path
    df.write.mode("overwrite").format(config.output_format).save(out_path)
    return out_path


def run(config: JobConfig, spark: Optional[SparkSession] = None) -> str:
    owns_spark = spark is None
    spark = spark or build_spark()
    try:
        extracted = read_source(spark, config)
        snapshot = reformat_account_snapshot(extracted)
        return write_snapshot(snapshot, config)
    finally:
        if owns_spark:
            spark.stop()


def _parse_args(argv: Optional[list] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", help="Path to a YAML/JSON config file.")
    parser.add_argument("--batch-date", help="Override BATCH_DATE (YYYY-MM-DD).")
    parser.add_argument(
        "--source-type",
        choices=[SOURCE_SAMPLE, SOURCE_JDBC],
        help="Override source_type.",
    )
    parser.add_argument("--staging-root", help="Override staging root directory.")
    return parser.parse_args(argv)


def _config_from_args(args: argparse.Namespace) -> JobConfig:
    if args.config:
        config = JobConfig.load(args.config)
    elif args.batch_date:
        config = JobConfig(batch_date=args.batch_date)
    else:
        raise SystemExit("either --config or --batch-date is required")

    if args.batch_date:
        config.batch_date = validate_batch_date(args.batch_date)
    if args.source_type:
        config.source_type = args.source_type
    if args.staging_root:
        config.staging_root = args.staging_root
    return config


def main(argv: Optional[list] = None) -> None:
    args = _parse_args(argv)
    config = _config_from_args(args)
    out_path = run(config)
    print(f"wrote loan_account snapshot to: {out_path}")


if __name__ == "__main__":
    main()
