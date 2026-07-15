# Loan-servicing lineage analysis

## Overview and scope

This is a static lineage analysis of the synthetic Ab Initio loan-servicing
estate. It uses only checked-in graph exports, XFR transforms, DML layouts,
SQL, PSETs, shell wrappers, and AutoSys JIL. No live database was queried, no
Ab Initio runtime was invoked, and no production behavior is inferred beyond
those artifacts. `analysis/LINEAGE.json` is the authoritative fact base for
the source and target systems, graph nodes, dependencies, column paths,
parameters, orchestration, and limitations documented here.

The source estate consists of Oracle loan-servicing OLTP tables and Teradata
reference dimensions. The target is the Teradata `LOAN_PORTFOLIO_MART`, a
daily reporting snapshot loaded by `LOAN_ID` UPSERT.

## Artifact inventory

| Artifact type | Count |
|---|---:|
| Ab Initio graphs (`graphs/`) | 7 |
| XFR transforms (`xfr/`) | 7 |
| DML record formats (`dml/`) | 10 |
| PSETs (`psets/`) | 7 |
| Oracle SQL files (`sql/oracle/`) | 5 |
| Teradata SQL files (`sql/teradata/`) | 2 |
| KornShell scripts (`scripts/`) | 4 |
| AutoSys JIL files (`scheduler/`) | 1 |

## Source-to-target narrative

1. `extract_loan_accounts` selects the daily account population from Oracle
   `LOAN_ACCOUNT`, joining `BORROWER` and `LOAN_PRODUCT`, and writes the
   `loan_account_snapshot` staging file.
2. `extract_payments` selects posted payments through `AS_OF_DATE` from
   Oracle `PAYMENT_TXN` and writes `payment_txn` staging records.
3. `cdc_loan_balances` compares previous and current account snapshots by
   `loan_id`. Its CDC output is an audit/status branch in this estate.
4. `rollup_payments` sorts payments and rolls them up by `loan_id` into
   `payment_rollup`.
5. `compute_outstanding_balance` left-joins the account snapshot to the
   payment rollup and produces `loan_balance_calc`, including accrued
   interest and outstanding balance.
6. `enrich_dimensions` joins the calculated record to borrower, product, and
   branch reference data, producing a mart-shaped file.
7. `load_loan_portfolio_mart` UPSERTs that file into Teradata
   `LOAN_PORTFOLIO_MART` by `LOAN_ID`.

The selected balance follows:

```text
OUTSTANDING_LOAN_BALANCE
  = ORIGINAL_PRINCIPAL
  - CUMULATIVE_PRINCIPAL_PAID
  + ACCRUED_INTEREST
  - WRITTEN_OFF_AMOUNT
```

## Table-level dependency inventory

| From | To | Via | Join key(s) / grouping | Filters / load rule |
|---|---|---|---|---|
| `ORACLE_LOAN_SERVICING.LOAN_ACCOUNT` | `loan_account_snapshot` | `extract_loan_accounts` | `BORROWER_ID`, `PRODUCT_ID` | `SNAPSHOT_DATE = :BATCH_DATE`; `ACCOUNT_STATUS IN ('OPEN','DELINQUENT')` |
| `ORACLE_LOAN_SERVICING.BORROWER` | `loan_account_snapshot` | `extract_loan_accounts` (SQL join only; borrower columns dropped at reformat) | `BORROWER_ID` | — |
| `ORACLE_LOAN_SERVICING.LOAN_PRODUCT` | `loan_account_snapshot` | `extract_loan_accounts` (SQL join only; product columns dropped at reformat) | `PRODUCT_ID` | — |
| `ORACLE_LOAN_SERVICING.PAYMENT_TXN` | `payment_txn_staging` | `extract_payments` | — | `PAYMENT_DATE <= :AS_OF_DATE`; `PAYMENT_STATUS = 'POSTED'` |
| `payment_txn_staging` | `payment_rollup` | `rollup_payments` | Group by `loan_id` | — |
| `loan_account_snapshot` | `loan_balance_calc` | `compute_outstanding_balance` | `loan_id`; left outer join | — |
| `payment_rollup` | `loan_balance_calc` | `compute_outstanding_balance` | `loan_id`; left outer join | — |
| `loan_balance_calc` | `loan_portfolio_mart_file` | `enrich_dimensions` | `loan_id`, `borrower_id`, `product_id`, `branch_id` | — |
| `ORACLE_LOAN_SERVICING.BORROWER` | `loan_portfolio_mart_file` | `enrich_dimensions` | `borrower_id` | — |
| `TERADATA_REFERENCE.PRODUCT_DIM` | `loan_portfolio_mart_file` | `enrich_dimensions` | `product_id` | — |
| `TERADATA_REFERENCE.BRANCH_DIM` | `loan_portfolio_mart_file` | `enrich_dimensions` | `branch_id` | `EFFECTIVE_DATE <= :AS_OF_DATE` |
| `loan_portfolio_mart_file` | `TERADATA_DW.LOAN_PORTFOLIO_MART` | `load_loan_portfolio_mart` | UPSERT key `LOAN_ID` | — |

## Column-level lineage for `LOAN_PORTFOLIO_MART`

The paths intentionally retain every named intermediate field rather than
collapsing the multi-hop transformations.

| Target column | Classification | Source column(s) | Transform / graph | Formula or rule |
|---|---|---|---|---|
| `LOAN_ID` | carry_forward | `LOAN_ACCOUNT.LOAN_ID` → `loan_account_snapshot.loan_id` → `loan_balance_calc.loan_id` → `loan_portfolio_mart.loan_id` | `extract_loan_accounts.xfr` / `compute_outstanding_balance.xfr` / `enrich_dimensions.xfr` / `load_loan_portfolio_mart.xfr` | Direct carry-forward through each stage |
| `BORROWER_ID` | carry_forward | `LOAN_ACCOUNT.BORROWER_ID` → `loan_account_snapshot.borrower_id` → `loan_balance_calc.borrower_id` → `loan_portfolio_mart.borrower_id` | Same account, balance, enrichment, and load transforms | Direct carry-forward |
| `BORROWER_NAME` | dimension_lookup | `BORROWER.BORROWER_NAME` → `borrower.borrower_name` → `loan_portfolio_mart.borrower_name` | `enrich_dimensions.xfr` / `enrich_dimensions` / load | Lookup by `borrower_id` |
| `RISK_SEGMENT` | dimension_lookup | `BORROWER.RISK_SEGMENT` → `borrower.risk_segment` → `loan_portfolio_mart.risk_segment` | `enrich_dimensions.xfr` / `enrich_dimensions` / load | Lookup by `borrower_id` |
| `PRODUCT_CODE` | dimension_lookup | `TERADATA_REFERENCE.PRODUCT_DIM.PRODUCT_CODE` → `product.product_code` → `loan_portfolio_mart.product_code` | `enrich_dimensions.xfr` / `enrich_dimensions` / load | Lookup by `product_id` |
| `PRODUCT_NAME` | dimension_lookup | `TERADATA_REFERENCE.PRODUCT_DIM.PRODUCT_NAME` → `product.product_name` → `loan_portfolio_mart.product_name` | `enrich_dimensions.xfr` / `enrich_dimensions` / load | Lookup by `product_id` |
| `BRANCH_CODE` | dimension_lookup | `TERADATA_REFERENCE.BRANCH_DIM.BRANCH_CODE` → `branch.branch_code` → `loan_portfolio_mart.branch_code` | `enrich_dimensions.xfr` / `enrich_dimensions` / load | Lookup by `branch_id`; effective on or before `AS_OF_DATE` |
| `BRANCH_REGION` | dimension_lookup | `TERADATA_REFERENCE.BRANCH_DIM.BRANCH_REGION` → `branch.branch_region` → `loan_portfolio_mart.branch_region` | `enrich_dimensions.xfr` / `enrich_dimensions` / load | Lookup by `branch_id`; effective on or before `AS_OF_DATE` |
| `ORIGINAL_PRINCIPAL` | carry_forward | `LOAN_ACCOUNT.ORIGINAL_PRINCIPAL` → `loan_account_snapshot.original_principal` → `loan_balance_calc.original_principal` → `loan_portfolio_mart.original_principal` | `extract_loan_accounts.xfr` / `compute_outstanding_balance.xfr` / `enrich_dimensions.xfr` / load | Direct carry-forward |
| `CUMULATIVE_PRINCIPAL_PAID` | aggregation | `PAYMENT_TXN.PRINCIPAL_COMPONENT` → `payment_txn.principal_component` → `payment_rollup.cumulative_principal_paid` → `loan_balance_calc.cumulative_principal_paid` → `loan_portfolio_mart.cumulative_principal_paid` | `extract_payments.xfr` / `rollup_payments.xfr` / `compute_outstanding_balance.xfr` / enrichment / load | Roll up `sum(payment_txn.principal_component)` by `loan_id` |
| `ACCRUED_INTEREST` | derived | `LOAN_ACCOUNT.ORIGINAL_PRINCIPAL`, `ANNUAL_INTEREST_RATE`, `ORIGINATION_DATE`, `SNAPSHOT_DATE` → `loan_account_snapshot.*` → `loan_balance_calc.accrued_interest` → `loan_portfolio_mart.accrued_interest` | `compute_outstanding_balance.xfr` / enrichment / load | `round(original_principal * annual_interest_rate * (days_between(origination_date, snapshot_date) / 365.0), 2)` |
| `WRITTEN_OFF_AMOUNT` | aggregation | `PAYMENT_TXN.WRITTEN_OFF_AMOUNT` → `payment_txn.written_off_amount` → `payment_rollup.written_off_amount` → `loan_balance_calc.written_off_amount` → `loan_portfolio_mart.written_off_amount` | `extract_payments.xfr` / `rollup_payments.xfr` / `compute_outstanding_balance.xfr` / enrichment / load | Roll up `sum(payment_txn.written_off_amount)` by `loan_id`; extraction has a POSTED guard |
| `OUTSTANDING_LOAN_BALANCE` | derived | `loan_balance_calc.original_principal`, `cumulative_principal_paid`, `accrued_interest`, `written_off_amount` → `loan_balance_calc.outstanding_loan_balance` → `loan_portfolio_mart.outstanding_loan_balance` | `compute_outstanding_balance.xfr` / `enrich_dimensions.xfr` / `load_loan_portfolio_mart.xfr` | `round(original_principal - cumulative_principal_paid + accrued_interest - written_off_amount, 2)` |
| `BALANCE_AS_OF_DATE` | carry_forward | `LOAN_ACCOUNT.SNAPSHOT_DATE` → `loan_account_snapshot.snapshot_date` → `loan_balance_calc.balance_as_of_date` → `loan_portfolio_mart.balance_as_of_date` | `extract_loan_accounts.xfr` / `compute_outstanding_balance.xfr` / enrichment / load | `balance_as_of_date = acct.snapshot_date` |
| `ACCOUNT_STATUS` | carry_forward | `LOAN_ACCOUNT.ACCOUNT_STATUS` → `loan_account_snapshot.account_status` → `loan_balance_calc.account_status` → `loan_portfolio_mart.account_status` | Account extraction / balance / enrichment / load transforms | Direct carry-forward |

## Visual flow and balance chain

```mermaid
flowchart LR
  LA["Oracle LOAN_ACCOUNT"] --> ELA["extract_loan_accounts"]
  B["Oracle BORROWER"] --> ELA
  LP["Oracle LOAN_PRODUCT"] --> ELA
  ELA --> LAS["loan_account_snapshot<br/>original_principal<br/>annual_interest_rate<br/>origination_date<br/>snapshot_date"]
  PT["Oracle PAYMENT_TXN<br/>principal_component<br/>written_off_amount<br/>payment_date"] --> EP["extract_payments"]
  EP --> PTS["payment_txn staging"]
  PTS --> RP["rollup_payments<br/>group by loan_id"]
  RP --> PR["payment_rollup<br/>cumulative_principal_paid<br/>written_off_amount"]
  LAS --> CDC["cdc_loan_balances<br/>status/audit branch"]
  LAS --> COB["compute_outstanding_balance"]
  PR --> COB
  COB --> LBC["loan_balance_calc<br/>original_principal<br/>cumulative_principal_paid<br/>accrued_interest<br/>written_off_amount<br/>outstanding_loan_balance"]
  BR["Oracle BORROWER"] --> ED["enrich_dimensions"]
  PD["Teradata PRODUCT_DIM"] --> ED
  BD["Teradata BRANCH_DIM"] --> ED
  LBC --> ED
  ED --> LPM["loan_portfolio_mart file<br/>outstanding_loan_balance"]
  LPM --> LOAD["load_loan_portfolio_mart"]
  LOAD --> MART["Teradata LOAN_PORTFOLIO_MART<br/>OUTSTANDING_LOAN_BALANCE"]
  LBC -. "round(original_principal - cumulative_principal_paid + accrued_interest - written_off_amount, 2)" .-> MART
```

## Field categories and runtime context

### Source columns

These originate in source systems: `LOAN_ACCOUNT.LOAN_ID`,
`BORROWER_ID`, `PRODUCT_ID`, `BRANCH_ID`, `ORIGINAL_PRINCIPAL`,
`ANNUAL_INTEREST_RATE`, `ORIGINATION_DATE`, `ACCOUNT_STATUS`,
`SNAPSHOT_DATE`; `PAYMENT_TXN.PRINCIPAL_COMPONENT`, `WRITTEN_OFF_AMOUNT`,
`PAYMENT_DATE`, and payment identifiers; borrower attributes from
`BORROWER`; and product/branch attributes from `PRODUCT_DIM` and
`BRANCH_DIM`.

### Intermediate fields

These are file or graph-stage fields, not independent business sources:
`loan_account_snapshot.*`, `payment_txn.*`, `payment_rollup.*`,
`loan_balance_calc.*`, and `loan_portfolio_mart.*`. They preserve, aggregate,
derive, or reshape values between stages.

### PSET/runtime parameters

`ENVIRONMENT`, `BATCH_DATE`, `AS_OF_DATE`, Oracle and Teradata connection
names, staging paths (`LOAN_ACCOUNT_SNAPSHOT_PATH`,
`PAYMENT_STAGING_PATH`, `PAYMENT_ROLLUP_PATH`, `BALANCE_CALC_PATH`,
`ENRICHED_LOAN_PATH`), `PREVIOUS_SNAPSHOT_PATH`, `CURRENT_SNAPSHOT_PATH`,
`CDC_OUTPUT_PATH`, `OUTPUT_DML`, `KEY_COLUMN`, `BALANCE_FORMULA`,
`TARGET_TABLE`, and `LOAD_MODE` control execution context and routing. They
are not source columns or derived measures.

### Derived fields

`payment_rollup.cumulative_principal_paid` and
`payment_rollup.written_off_amount` are aggregations. In
`loan_balance_calc`, `accrued_interest` and
`outstanding_loan_balance` are derived values. The mart receives those
results after enrichment and loading.

## Orchestration context

`scheduler/loan_servicing.jil` defines the daily box. Account and payment
extracts start independently; CDC follows the account extract, rollup follows
the payment extract, balance calculation waits for CDC and rollup, enrichment
follows balance calculation, and the mart load follows enrichment. The JIL
dependency on CDC is distinct from the observed data path: the balance graph
reads the extract snapshot path rather than the CDC output path.

## Analysis limitations & discrepancies

The following findings are reproduced from the authoritative lineage fact base:

1. The playbook and README reference `.agents/skills/abinitio-lineage-analysis/SKILL.md`, but this file is not present in the checked-out repository. Artifact conventions were inferred from `README.md`, the expected answer keys, and the estate files.
2. `extract_loan_accounts.mp` declares `dml/loan_account_snapshot.dml` on its input while its SQL selects 16 columns, including borrower/product columns; its reformat declares `dml/loan_account.dml` (10 fields). The borrower/product columns are dropped at the reformat and are not carried into `loan_account_snapshot`; borrower, product, and branch attributes are re-sourced later in `enrich_dimensions`.
3. `cdc_loan_balances.mp` writes `$CDC_OUTPUT_PATH` (`.../loan_account_cdc/...`), but no downstream graph reads that path. `compute_outstanding_balance` reads `$LOAN_ACCOUNT_SNAPSHOT_PATH` (`.../loan_account/...`), the extract output. The JIL still waits for CDC before balance calculation, so CDC is a status/audit branch in this estate.
4. `sql/oracle/extract_disbursements.sql` and `dml/loan_disbursement.dml` exist, but `LOAN_DISBURSEMENT` is not wired into any graph and does not reach `LOAN_PORTFOLIO_MART`.
5. The Teradata reference DDL defines `RATE_INDEX`, but no graph, XFR, or PSET references it; it is orphaned/unused.
6. `loan_account.dml` uses `date("YYYY-MM-DD")` for `origination_date`, while `loan_account_snapshot.dml` uses `date(",")` for `origination_date` and `snapshot_date`. Date-format normalization is implied at the reformat but not expressed in the XFR.
7. The payment normalize step applies `if PAYMENT_STATUS == POSTED` to `written_off_amount` even though the source SQL already filters `PAYMENT_STATUS = 'POSTED'`; the guard is redundant under the SQL filter.
