# PySpark migration — `extract_loan_accounts`

This directory is a **PySpark reimplementation** of the Ab Initio graph
[`graphs/extract_loan_accounts.mp`](../graphs/extract_loan_accounts.mp). It
reproduces the existing logic **value-for-value**. The Ab Initio artifacts in
the repository root remain the **source of truth**; nothing here modifies them.

## Ab Initio → PySpark component mapping

| Ab Initio component (`.mp`)                     | Type          | PySpark equivalent |
|-------------------------------------------------|---------------|--------------------|
| `oracle_input_loan_accounts`                    | `INPUT_TABLE` | `extract_loan_accounts.read_source` (JDBC pushdown of the verbatim SQL, or sample-file join) |
| `reformat_account_snapshot`                     | `REFORMAT`    | `transform.reformat_account_snapshot` (pure, unit-tested) |
| `staging_output`                                | `OUTPUT_FILE` | `extract_loan_accounts.write_snapshot` |
| `parameter BATCH_DATE`, PSET `define`s          | parameters    | `config.JobConfig` (YAML/JSON/CLI) |

| Ab Initio artifact                              | PySpark equivalent |
|-------------------------------------------------|--------------------|
| `sql/oracle/extract_loan_accounts.sql`          | pushed down verbatim on the JDBC path; reproduced as a DataFrame join + filters on the sample path |
| `xfr/extract_loan_accounts.xfr`                 | `transform.reformat_account_snapshot` |
| `dml/loan_account.dml` (reformat **input**)     | `schemas.LOAN_ACCOUNT_SCHEMA` |
| `dml/loan_account_snapshot.dml` (**output**)    | `schemas.LOAN_ACCOUNT_SNAPSHOT_SCHEMA` |
| `dml/borrower.dml`, `dml/loan_product.dml`      | `schemas.BORROWER_SCHEMA`, `schemas.LOAN_PRODUCT_SCHEMA` (sample-path join only) |
| `psets/extract_loan_accounts.pset`              | `config/*.yaml` + `config.JobConfig` |

## Layout

```
pyspark/
  loan_pipeline/
    schemas.py                 # DML → Spark StructType (DecimalType, DateType, StringType)
    transform.py               # the XFR, as a pure DataFrame function
    extract_loan_accounts.py   # read_source / reformat / write_snapshot + CLI
    config.py                  # replaces the PSET define directives
  config/
    extract_loan_accounts.sample.yaml   # sample-file (local) path
    extract_loan_accounts.jdbc.yaml     # live-Oracle JDBC pushdown path
  data/demo/                   # broader demo dataset for coverage tests
  tests/
    test_parity.py             # value-for-value parity against data/sample
    test_demo_data.py          # broader-scenario coverage (data/demo)
    test_config.py             # config + batch_date validation (SQL-injection guard)
  requirements.txt
```

## Demo dataset & test coverage

Beyond the minimal shared `data/sample/*.dat` inputs (left untouched), a broader
dataset lives in [`data/demo/`](data/demo/README.md) and drives
`tests/test_demo_data.py`. It covers DELINQUENT inclusion, several excluded
statuses (CLOSED/PAID_OFF/WRITTEN_OFF), alternate snapshot dates filtered by
`:BATCH_DATE`, inner-join drops for a missing borrower/product, and decimal edge
cases (min `15000.50` and max `9999999999999.99` principals).

`batch_date` is validated to a strict `YYYY-MM-DD` before it is interpolated
into the pushed-down Oracle SQL (`config.validate_batch_date`), so no arbitrary
string can reach the query.

## The transform (XFR parity)

`xfr/extract_loan_accounts.xfr` does exactly two things, and so does
`reformat_account_snapshot`:

1. **Pass through** the ten base fields 1:1 —
   `loan_id, borrower_id, product_id, branch_id, original_principal,
   annual_interest_rate, term_months, origination_date, account_status,
   snapshot_date`.
2. **Seed** four new fields with constants —
   `cumulative_principal_paid = 0`, `cumulative_interest_paid = 0`,
   `written_off_amount = 0` (each `DecimalType(15,2)` via `F.lit`), and
   `balance_status = "SNAPSHOT"`.

The six **dimension columns** projected by the Oracle SQL
(`BORROWER_NAME, POSTAL_CODE, RISK_SEGMENT, PRODUCT_CODE, PRODUCT_NAME,
DEFAULT_INTEREST_RATE`) are **dropped** by the REFORMAT — they are re-sourced
downstream in `enrich_dimensions` and are deliberately **not** carried through.

## DML → Spark type mapping

Money and rate fields use **`DecimalType`** (never `DoubleType`/floats) to
preserve fixed-point precision/scale:

| Ab Initio DML        | Spark type          | Fields |
|----------------------|---------------------|--------|
| `decimal("10")`      | `DecimalType(10, 0)` | `loan_id, borrower_id, product_id, branch_id` |
| `decimal("15.2")`    | `DecimalType(15, 2)` | `original_principal`, `cumulative_principal_paid`, `cumulative_interest_paid`, `written_off_amount` |
| `decimal("7.5")`     | `DecimalType(7, 5)`  | `annual_interest_rate` |
| `decimal("4")`       | `DecimalType(4, 0)`  | `term_months` |
| `date(<delim>)`      | `DateType`           | `origination_date, snapshot_date` |
| `string(<delim>)`    | `StringType`         | `account_status, balance_status` |

## DML labeling inconsistency (resolved)

The graph's `INPUT_TABLE` (`oracle_input_loan_accounts`) tags
`record_format = "dml/loan_account_snapshot.dml"`, but the REFORMAT's
`input_record_format` is `dml/loan_account.dml`, and the XFR's `in.*` fields
(11/10 base fields, no `cumulative_*`/`written_off_amount`/`balance_status`)
confirm the **true reformat input is `dml/loan_account.dml`**. This migration
resolves the inconsistency in favor of `loan_account.dml` for the input schema;
`loan_account_snapshot.dml` is used only for the output.

## Running

Sample-file path (default; no live Oracle required — static, synthetic estate):

```bash
pip install -r requirements.txt
python -m loan_pipeline.extract_loan_accounts \
  --config config/extract_loan_accounts.sample.yaml
```

Live-Oracle JDBC pushdown path (requires an Oracle JDBC driver on the classpath
and connection credentials):

```bash
python -m loan_pipeline.extract_loan_accounts \
  --config config/extract_loan_accounts.jdbc.yaml
```

CLI flags (`--batch-date`, `--source-type`, `--staging-root`) override the
config file. The output is written to
`${staging_root}/loan_account/${BATCH_DATE}`, mirroring the PSET
`LOAN_ACCOUNT_SNAPSHOT_PATH = ${AI_STAGING_DIR}/loan_account/${BATCH_DATE}`.

## Tests

```bash
python -m pytest tests/ -q
```

The parity test runs the job against the checked-in `data/sample/*.dat` inputs
and asserts the output matches expected values field-for-field, covering:
decimal precision/scale fidelity, the zeroed accumulators, the literal
`"SNAPSHOT"` balance_status, the `WHERE` filters, and the absence of dimension
columns.
