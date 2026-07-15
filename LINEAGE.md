# `TERADATA_DW.LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` lineage

Static source-to-target lineage extracted from the graph exports, SQL, XFR transforms, and DML layouts. The machine-readable form is [`LINEAGE.json`](LINEAGE.json).

## End-to-end result

The target is populated by:

```text
LOAN_ACCOUNT.ORIGINAL_PRINCIPAL
  - CUMULATIVE_PRINCIPAL_PAID (from PAYMENT_TXN.PRINCIPAL_COMPONENT)
  + ACCRUED_INTEREST
  - WRITTEN_OFF_AMOUNT (from PAYMENT_TXN.WRITTEN_OFF_AMOUNT)
```

The two payment measures are extracted into payment staging, rolled up by `loan_id`, joined to the account snapshot, and combined by `compute_outstanding_balance`. The resulting balance is carried through dimension enrichment and loaded by UPSERT into Teradata.

## Source-field chains

### `LOAN_ACCOUNT.ORIGINAL_PRINCIPAL`

`LOAN_ACCOUNT.ORIGINAL_PRINCIPAL` is selected by `sql/oracle/extract_loan_accounts.sql` and enters the `loan_account` input DML record. `xfr/extract_loan_accounts.xfr` maps it to `loan_account_snapshot.original_principal`. The `compute_outstanding_balance` graph joins that snapshot to the payment rollup, and `xfr/compute_outstanding_balance.xfr` carries it to `loan_balance_calc.original_principal`. It participates in accrued interest and the outstanding-balance formula. `xfr/enrich_dimensions.xfr` carries the balance result into `loan_portfolio_mart`, and `xfr/load_loan_portfolio_mart.xfr` maps the enriched balance to `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE`.

### `PAYMENT_TXN.PRINCIPAL_COMPONENT`

`PAYMENT_TXN.PRINCIPAL_COMPONENT` is selected by `sql/oracle/extract_payments.sql` and normalized by `xfr/extract_payments.xfr` into payment staging `payment_txn.principal_component`. `rollup_payments` sorts by `loan_id, payment_date, payment_id` and `xfr/rollup_payments.xfr` accumulates the field into `payment_rollup.cumulative_principal_paid`. The compute graph joins this rollup by `loan_id`; `xfr/compute_outstanding_balance.xfr` maps it to `loan_balance_calc.cumulative_principal_paid`, where it is subtracted in the outstanding-balance formula. It is then carried through `loan_portfolio_mart` and into the target balance.

### `PAYMENT_TXN.WRITTEN_OFF_AMOUNT`

`PAYMENT_TXN.WRITTEN_OFF_AMOUNT` is selected by `sql/oracle/extract_payments.sql`. The payment XFR preserves it for posted records (otherwise assigning zero), and payment staging contains `payment_txn.written_off_amount`. `xfr/rollup_payments.xfr` sums it by `loan_id` into `payment_rollup.written_off_amount`; the compute XFR maps it to `loan_balance_calc.written_off_amount`, where it is subtracted in the balance formula. Enrichment and load carry the resulting balance to the target.

### `LOAN_ACCOUNT.ANNUAL_INTEREST_RATE`

`LOAN_ACCOUNT.ANNUAL_INTEREST_RATE` is selected by the account extraction SQL, mapped through `loan_account.annual_interest_rate` and `loan_account_snapshot.annual_interest_rate`, and consumed by the accrued-interest expression in `xfr/compute_outstanding_balance.xfr`. The resulting accrued interest contributes to the outstanding balance, which is carried by enrichment and load to the target.

### `LOAN_ACCOUNT.ORIGINATION_DATE`

`LOAN_ACCOUNT.ORIGINATION_DATE` is selected by the account extraction SQL, mapped through `loan_account.origination_date` and `loan_account_snapshot.origination_date`, and used by `days_between` in the accrued-interest expression. That result flows through `loan_balance_calc`, `loan_portfolio_mart`, and the final load to the target.

### `LOAN_ACCOUNT.SNAPSHOT_DATE`

`LOAN_ACCOUNT.SNAPSHOT_DATE` is selected and filtered by batch date in the account extraction SQL, mapped through `loan_account.snapshot_date` and `loan_account_snapshot.snapshot_date`, and used by `days_between` in accrued interest. The same snapshot date is also assigned to `loan_balance_calc.balance_as_of_date` and carried into the mart-shaped record. Its accrued-interest contribution reaches the target balance.

## Exact formulas

From `xfr/compute_outstanding_balance.xfr`:

```text
out.accrued_interest :: round(
    acct.original_principal
    * acct.annual_interest_rate
    * (days_between(acct.origination_date, acct.snapshot_date) / 365.0), 2);
```

```text
out.outstanding_loan_balance :: round(
    out.original_principal
    - out.cumulative_principal_paid
    + out.accrued_interest
    - out.written_off_amount, 2);
```

## Mermaid dataflow

```mermaid
flowchart LR
  OP["LOAN_ACCOUNT.ORIGINAL_PRINCIPAL"] -->|extract_loan_accounts / extract_loan_accounts.xfr| OPI["loan_account_snapshot.original_principal"]
  OPI -->|compute_outstanding_balance / compute_outstanding_balance.xfr| BOP["loan_balance_calc.original_principal"]
  BOP -->|accrued-interest input| AI["loan_balance_calc.accrued_interest"]

  PC["PAYMENT_TXN.PRINCIPAL_COMPONENT"] -->|extract_payments / extract_payments.xfr| PSC["payment_txn.principal_component"]
  PSC -->|rollup_payments / rollup_payments.xfr| CPP["payment_rollup.cumulative_principal_paid"]
  CPP -->|compute_outstanding_balance / compute_outstanding_balance.xfr| BCPP["loan_balance_calc.cumulative_principal_paid"]

  WO["PAYMENT_TXN.WRITTEN_OFF_AMOUNT"] -->|extract_payments / extract_payments.xfr| WOS["payment_txn.written_off_amount"]
  WOS -->|rollup_payments / rollup_payments.xfr| WOR["payment_rollup.written_off_amount"]
  WOR -->|compute_outstanding_balance / compute_outstanding_balance.xfr| BW["loan_balance_calc.written_off_amount"]

  AIR["LOAN_ACCOUNT.ANNUAL_INTEREST_RATE"] -->|extract_loan_accounts / extract_loan_accounts.xfr| AIRS["loan_account_snapshot.annual_interest_rate"]
  OD["LOAN_ACCOUNT.ORIGINATION_DATE"] -->|extract_loan_accounts / extract_loan_accounts.xfr| ODS["loan_account_snapshot.origination_date"]
  SD["LOAN_ACCOUNT.SNAPSHOT_DATE"] -->|extract_loan_accounts / extract_loan_accounts.xfr| SDS["loan_account_snapshot.snapshot_date"]
  AIRS -->|accrued-interest input| AI
  ODS -->|accrued-interest input| AI
  SDS -->|accrued-interest input| AI

  BOP -->|outstanding-balance formula| BAL["loan_balance_calc.outstanding_loan_balance"]
  BCPP -->|outstanding-balance formula| BAL
  AI -->|outstanding-balance formula| BAL
  BW -->|outstanding-balance formula| BAL
  BAL -->|enrich_dimensions / enrich_dimensions.xfr| EBAL["loan_portfolio_mart.outstanding_loan_balance"]
  EBAL -->|load_loan_portfolio_mart / load_loan_portfolio_mart.xfr| TARGET["TERADATA_DW.LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE"]
```

`PAYMENT_TXN.PAYMENT_DATE` is retained by payment normalization and used by the rollup's sort/order and `payment_as_of_date`; it is supporting rollup metadata, not a direct input to the outstanding-balance formula.
