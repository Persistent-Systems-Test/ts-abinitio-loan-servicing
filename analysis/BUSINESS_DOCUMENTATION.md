# Loan Portfolio Mart: Business Documentation

## Purpose of the mart

`LOAN_PORTFOLIO_MART` is a reporting dataset that brings together one
record for each loan account at a reporting snapshot. It is designed for
business users such as portfolio managers, credit and risk teams, finance
analysts, servicing operations, and management-reporting teams.

The mart combines account information, payment activity, calculated interest
and balance measures, and descriptive information about the borrower, loan
product, and servicing branch. Users can use it to review portfolio size,
repayment progress, write-offs, account status, and balances as of a stated
date.

This is a **synthetic estate**. The documentation is derived from static
artifacts—graph exports, transformation files, record layouts, and SQL
definitions. It was not produced from a live database and does not require or
use an Ab Initio runtime.

## What information is included

### Account and snapshot information

Each account record includes identifiers such as the loan, borrower, product,
and branch. It also includes the original principal, account status, and the
date represented by the record.

The **snapshot date** is the reporting point for the account. It identifies
the account information and balance calculation date being represented. The
account extraction selects records for the requested batch date, while payment
activity is limited to payments posted on or before the requested as-of date.
This allows reports to describe the portfolio at a consistent point in time.

### Borrower, product, and branch enrichment

The mart adds descriptive information after the balance is calculated:

- Borrower information includes the borrower name and risk segment.
- Product information includes the product code and product name.
- Branch information includes the branch code and region.

These dimensions help users group and interpret the portfolio. They do not
calculate the outstanding balance itself. The balance value is carried from
the account and payment calculation through the enrichment step.

### Payment measures

Posted payment transactions provide payment dates, principal amounts,
interest amounts, and write-off amounts.

Payments are grouped by loan. The mart pipeline calculates a cumulative
principal-paid measure by adding the principal portion of each posted payment.
It also carries a payment as-of date representing the latest payment date in
the group. Cumulative interest paid is available in the payment rollup as an
intermediate measure, although it is not a term in the outstanding-balance
formula documented here.

### Write-offs

A write-off amount represents an amount recognized as written off from the
loan. Posted payment records carry their write-off amount into the payment
rollup, where write-offs are added by loan. The resulting total is subtracted
from the calculated balance so that amounts written off do not remain in the
reported outstanding balance.

### Accrued interest

Accrued interest estimates interest for the period between the loan's
origination date and its snapshot date. In plain language, the calculation
starts with the original principal, applies the annual interest rate, and
adjusts it for the number of days in that period.

The calculation uses a **365-day basis**. It is rounded to two decimal places.
This is a static representation of the logic defined in the transformation
artifact; it is not a statement about a live servicing system's interest
policy.

## Business meaning of outstanding loan balance

`OUTSTANDING_LOAN_BALANCE` represents the calculated amount still outstanding
for a loan at the snapshot date, after considering principal already repaid,
interest accrued through that date, and amounts written off.

The calculation is:

1. Start with the original principal.
2. Subtract cumulative principal paid.
3. Add accrued interest through the snapshot date.
4. Subtract written-off amounts.
5. Round the result to two decimal places.

In compact form:

**Original principal − principal repaid + interest accrued − written-off
amounts = outstanding loan balance**

The result is carried through the enrichment record and then loaded into the
mart as `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE`.

## Lineage summary

The table below shows the complete source-to-target path for the balance
drivers. `PAYMENT_DATE` supports payment ordering and the payment rollup's
as-of date; it is not directly added to or subtracted from the balance.

| Source table.column | Intermediate field | Graph / XFR hop | Final mart column |
|---|---|---|---|
| `LOAN_ACCOUNT.ORIGINAL_PRINCIPAL` | `loan_account_snapshot.original_principal` → `loan_balance_calc.original_principal` | `extract_loan_accounts` / `xfr/extract_loan_accounts.xfr` → `compute_outstanding_balance` / `xfr/compute_outstanding_balance.xfr` (`acct` carry-forward) | `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` through the balance formula, enrichment, and load |
| `LOAN_ACCOUNT.ANNUAL_INTEREST_RATE` | `loan_account_snapshot.annual_interest_rate` | `extract_loan_accounts` / `xfr/extract_loan_accounts.xfr` → `compute_outstanding_balance` / `xfr/compute_outstanding_balance.xfr` (accrued-interest input) | `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` through accrued interest |
| `LOAN_ACCOUNT.ORIGINATION_DATE` | `loan_account_snapshot.origination_date` | `extract_loan_accounts` / `xfr/extract_loan_accounts.xfr` → `compute_outstanding_balance` / `xfr/compute_outstanding_balance.xfr` (day-count input) | `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` through accrued interest |
| `LOAN_ACCOUNT.SNAPSHOT_DATE` | `loan_account_snapshot.snapshot_date` | `extract_loan_accounts` / `xfr/extract_loan_accounts.xfr` → `compute_outstanding_balance` / `xfr/compute_outstanding_balance.xfr` (day-count input) | `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` through accrued interest |
| `PAYMENT_TXN.PRINCIPAL_COMPONENT` | `payment_txn.principal_component` → `payment_rollup.cumulative_principal_paid` → `loan_balance_calc.cumulative_principal_paid` | `extract_payments` / `xfr/extract_payments.xfr` → `rollup_payments` / `xfr/rollup_payments.xfr` → `compute_outstanding_balance` / `xfr/compute_outstanding_balance.xfr` (`payments` carry-forward) | `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` through principal repayment |
| `PAYMENT_TXN.PAYMENT_DATE` | `payment_txn.payment_date` → `payment_rollup.payment_as_of_date` | `extract_payments` / `xfr/extract_payments.xfr` → `rollup_payments` / `xfr/rollup_payments.xfr` (ordering and latest-date rollup) | Supports the snapshot context; not a direct balance term |
| `PAYMENT_TXN.WRITTEN_OFF_AMOUNT` | `payment_txn.written_off_amount` → `payment_rollup.written_off_amount` → `loan_balance_calc.written_off_amount` | `extract_payments` / `xfr/extract_payments.xfr` → `rollup_payments` / `xfr/rollup_payments.xfr` → `compute_outstanding_balance` / `xfr/compute_outstanding_balance.xfr` (`payments` carry-forward) | `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` through write-off subtraction |

After the balance calculation, the relevant field is carried by
`enrich_dimensions` into the mart-shaped record and mapped by
`load_loan_portfolio_mart` into the physical reporting table.

## Important interpretation notes

- This documentation describes the logic represented by checked-in static
  artifacts, not live balances or production operating procedures.
- The pipeline uses posted payments for the payment measures described here.
- The snapshot and as-of dates determine which account and payment records are
  represented in a given run.
- Borrower, product, and branch descriptions provide context and grouping
  capabilities; they do not change the balance formula.
- Runtime parameter sets contain paths, dates, and connection metadata. They
  are execution settings, not business source columns.
