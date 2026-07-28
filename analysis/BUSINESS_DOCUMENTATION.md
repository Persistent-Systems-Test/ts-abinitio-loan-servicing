# Business documentation — the loan portfolio mart and its new interest-rate field

## What this mart is for

The loan portfolio mart is the reporting table that portfolio analysts and
finance users query. It holds **one row per loan account per daily snapshot**,
combining what the loan servicing system knows about the account (how much was
originally lent, the contractual rate, the account's standing) with what has been
paid to date, and with descriptive attributes of the borrower, the product and the
branch.

It is a read-only reporting copy. Nothing is entered here; every value arrives
from the loan servicing system of record through a nightly batch process.

## What each field means

| Field | Plain-language meaning |
|---|---|
| Loan identifier | The account number that uniquely identifies the loan. |
| Borrower identifier and name | Who owes the money. |
| Risk segment | The borrower's internal risk grouping. |
| Product code and name | Which lending product the loan was sold under. |
| Branch code and region | Where the loan sits for reporting and ownership. |
| Original principal | The amount originally lent. |
| Cumulative principal paid | How much of the principal the borrower has repaid so far. |
| Accrued interest | Interest earned but not yet paid, as of the snapshot date. |
| Written-off amount | Amounts formally written off as uncollectible. |
| Outstanding loan balance | What the borrower still owes (see the calculation below). |
| **Interest rate (new)** | The account's contractual annual interest rate. |
| Balance as-of date | The business date the row describes. |
| Account status | Whether the account is open, delinquent, and so on. |

## The business meaning of the new interest-rate field

The new field is the **annual interest rate agreed on the loan contract for that
specific account** — for example `0.05250` meaning 5.25% per year. It is the rate
the servicing system uses to accrue interest on that account.

Two points matter for interpretation:

- It is the **account-level** rate, not the product's advertised or default rate.
  Two loans on the same product can legitimately show different rates because of
  pricing, discounts or repricing at origination.
- It is the **same** rate the mart already uses internally to work out accrued
  interest. Publishing it makes an input that was previously hidden inside the
  calculation visible next to the result, so a balance can be explained without
  going back to the servicing system.

The value is copied through the pipeline unchanged — no rounding, conversion or
recalculation happens between the servicing system and the report. It is expressed
as a decimal fraction of one year, so a report that wants "5.25%" must multiply by
100.

## How the outstanding balance is calculated

In plain English, for each loan on each snapshot date:

> Start with the amount originally lent. Subtract everything the borrower has
> repaid against principal. Add the interest earned but not yet paid. Subtract
> anything written off. The result is the outstanding balance.

The "interest earned but not yet paid" part is worked out from the original
principal, the account's annual interest rate, and the number of days between when
the loan started and the snapshot date, apportioned over a 365-day year. This is
exactly why the rate was already flowing through the pipeline before it was added
to the report.

## Data freshness and as-of behaviour

- The mart is refreshed by a nightly batch chain: extract from the servicing
  system, aggregate payments, calculate balances, add descriptive attributes, load
  the mart.
- Each row is stamped with a balance as-of date. Only accounts that are open or
  delinquent on the batch date are extracted.
- Loading is an update-or-insert on the loan identifier, so a loan's row is
  replaced when it is reprocessed for a later date.
- Because the interest-rate field is new, rows loaded before this change have it
  empty until each account is next processed. A historical backfill is needed if
  reporting requires the rate on older snapshots.
- Payments are included when they are posted; payments still in flight are
  excluded, so repaid amounts can lag the borrower's own view by a day.

## Caveats

- This estate is **synthetic**. The sample files contain invented accounts,
  borrowers and payments for demonstration and testing only; no real customer data
  and no production figures are present.
- Numbers here must not be used for regulatory, financial or customer-facing
  reporting.
- The analysis behind this document is based on reading the checked-in pipeline
  definitions, not on running the pipeline against a live database, so it
  describes intended behaviour rather than observed row-level results.

## Appendix — technical mapping

| Business field | Mart column | Physical source | Type |
|---|---|---|---|
| Interest rate (new) | `TERADATA_DW.LOAN_PORTFOLIO_MART.INTEREST_RATE` | `ORACLE_LOAN_SERVICING.LOAN_ACCOUNT.ANNUAL_INTEREST_RATE` | `DECIMAL(7,5)` |
| Outstanding loan balance | `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` | derived — see `analysis/LINEAGE.md` | `DECIMAL(15,2)` |
| Original principal | `LOAN_PORTFOLIO_MART.ORIGINAL_PRINCIPAL` | `LOAN_ACCOUNT.ORIGINAL_PRINCIPAL` | `DECIMAL(15,2)` |
| Cumulative principal paid | `LOAN_PORTFOLIO_MART.CUMULATIVE_PRINCIPAL_PAID` | aggregated `PAYMENT_TXN.PRINCIPAL_COMPONENT` | `DECIMAL(15,2)` |
| Accrued interest | `LOAN_PORTFOLIO_MART.ACCRUED_INTEREST` | derived from principal, rate and day count | `DECIMAL(15,2)` |
| Written-off amount | `LOAN_PORTFOLIO_MART.WRITTEN_OFF_AMOUNT` | aggregated `PAYMENT_TXN.WRITTEN_OFF_AMOUNT` | `DECIMAL(15,2)` |
| Balance as-of date | `LOAN_PORTFOLIO_MART.BALANCE_AS_OF_DATE` | `LOAN_ACCOUNT.SNAPSHOT_DATE` | `DATE` |

Batch chain (nightly): `extract_loan_accounts` and `extract_payments` →
`cdc_loan_balances` / `rollup_payments` → `compute_outstanding_balance` →
`enrich_dimensions` → `load_loan_portfolio_mart`. Interest-rate path through that
chain: `loan_account_snapshot.annual_interest_rate` →
`loan_balance_calc.annual_interest_rate` → `loan_portfolio_mart.interest_rate` →
`LOAN_PORTFOLIO_MART.INTEREST_RATE`.
