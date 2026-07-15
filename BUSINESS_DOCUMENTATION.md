# Business documentation: Outstanding loan balance

This document explains, in business terms, how `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` is produced in this synthetic loan-servicing estate.

## What `LOAN_PORTFOLIO_MART` is

`LOAN_PORTFOLIO_MART` is a Teradata reporting mart. In plain language, it is the reporting table used to give a current view of each loan for business reporting and analysis.

It is refreshed daily, one loan at a time. The mart does not just store the balance figure; it also adds descriptive context about:

- the **borrower**,
- the **product**, and
- the **branch**.

That context is called **dimension enrichment**. It means the system takes a core loan record and adds helpful labels and descriptors so the report is easier to read and use.

## What the key business terms mean

### Principal paid

This is the part of a payment that reduces the amount originally borrowed.

### Write-off amount

This is the amount the business has decided not to expect to collect from the borrower.

### Accrued interest

This is interest that has built up over time since the loan was originated. In this estate, it is calculated using:

- the original loan amount,
- the annual interest rate,
- the number of days between the origination date and the snapshot date.

### Snapshot date

This is the date the loan is being measured as of. It is the business cut-off date for the balance calculation.

## What `OUTSTANDING_LOAN_BALANCE` means

`OUTSTANDING_LOAN_BALANCE` is the amount the borrower still owes as of the snapshot date.

In plain language, it is:

> original loan amount, minus principal repaid, plus interest that has built up since the loan began, minus any amounts written off

The final result is rounded to cents.

## Formula in business language

The balance is calculated as:

1. Start with the **original loan amount**.
2. Subtract **principal repaid**.
3. Add **interest accrued since origination**.
4. Subtract **amounts written off**.
5. Round the result to the nearest cent.

The interest portion uses the annual rate and a day count based on a 365-day year.

## Lineage summary for the six business fields

The table below shows the verified path from the source data to the final mart field.

| Source table.column | Intermediate field | Graph / XFR hop | Final mart column |
|---|---|---|---|
| `LOAN_ACCOUNT.ORIGINAL_PRINCIPAL` | `loan_account_snapshot.original_principal` | `extract_loan_accounts` → `xfr/extract_loan_accounts.xfr` → `compute_outstanding_balance` | `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` |
| `PAYMENT_TXN.PRINCIPAL_COMPONENT` | `payment_txn.principal_component` → `payment_rollup.cumulative_principal_paid` | `extract_payments` → `xfr/extract_payments.xfr` → `rollup_payments` → `xfr/rollup_payments.xfr` → `compute_outstanding_balance` | `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` |
| `PAYMENT_TXN.WRITTEN_OFF_AMOUNT` | `payment_txn.written_off_amount` → `payment_rollup.written_off_amount` | `extract_payments` → `xfr/extract_payments.xfr` → `rollup_payments` → `xfr/rollup_payments.xfr` → `compute_outstanding_balance` | `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` |
| `LOAN_ACCOUNT.ANNUAL_INTEREST_RATE` | `loan_account_snapshot.annual_interest_rate` | `extract_loan_accounts` → `xfr/extract_loan_accounts.xfr` → `compute_outstanding_balance` | `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` |
| `LOAN_ACCOUNT.ORIGINATION_DATE` | `loan_account_snapshot.origination_date` | `extract_loan_accounts` → `xfr/extract_loan_accounts.xfr` → `compute_outstanding_balance` | `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` |
| `LOAN_ACCOUNT.SNAPSHOT_DATE` | `loan_account_snapshot.snapshot_date` → `loan_balance_calc.balance_as_of_date` | `extract_loan_accounts` → `xfr/extract_loan_accounts.xfr` → `compute_outstanding_balance` | `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` |

## How the business flow works

1. **Loan account data** is pulled from Oracle.
2. **Payment data** is pulled from Oracle and cleaned up.
3. Payment amounts are **rolled up by loan** to total what has been paid.
4. The loan snapshot is combined with the payment totals.
5. The balance is calculated using original amount, payments, interest, and write-offs.
6. Borrower, product, and branch details are added for reporting.
7. The finished record is loaded into the Teradata reporting mart.

## Important note about this estate

This repository is a **synthetic estate** built for analysis and demonstration.

That means this documentation is based on **static artifacts** only:

- graph exports,
- SQL text,
- transform rules,
- record layouts.

It is **not** based on a live database connection or a running Ab Initio environment.

## Ab Initio terms used here

- **Graph**: a design file that shows how data moves from one step to the next.
- **XFR**: a transform file that defines how fields are copied or calculated.
- **DML**: a record layout that describes the fields in a file or record.
- **Mart**: a reporting table used for business analysis.

## Short business summary

The outstanding loan balance tells the business how much the borrower still owes after taking into account principal repayments, accrued interest, and any write-offs. The mart combines that balance with borrower, product, and branch details so it can be reported in a business-friendly way.
