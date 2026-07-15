# Retail loan portfolio mart: business documentation

## What this mart represents

`LOAN_PORTFOLIO_MART` is a daily as-of snapshot of the retail loan portfolio.
It brings together each included loan, its borrower and product context,
branch context, principal and interest amounts, write-offs, current
outstanding balance, status, and the date the balance represents. It is
intended for reporting and portfolio analysis rather than for entering or
servicing a loan.

## Business data dictionary

| Business field | Plain-language meaning |
|---|---|
| Borrower name | The person or customer associated with the loan. |
| Risk segment | A portfolio classification indicating the borrower's risk grouping. |
| Product code | The short identifier for the loan product. |
| Product name | The human-readable name of the loan product. |
| Branch code | The identifier of the servicing or originating branch. |
| Branch region | The geographic or operating region associated with the branch. |
| Original principal | The principal amount established when the loan was originated. |
| Cumulative principal paid | The total principal repaid through the snapshot date. Interest payments are not included in this amount. |
| Accrued interest | Interest calculated for the elapsed period from origination to the snapshot date using the account's annual interest rate. |
| Written-off amount | The amount recorded as written off from the loan's payment activity. |
| Outstanding loan balance | The calculated amount still outstanding after principal repayments, accrued interest, and write-offs are considered. |
| Balance as-of date | The date through which the account and payment information is represented. |
| Account status | The account's servicing status; the account extraction includes `OPEN` and `DELINQUENT` accounts. |

The mart also carries `LOAN_ID` and `BORROWER_ID`, which identify the loan
and borrower for joins and reporting.

## Meaning of outstanding loan balance

`OUTSTANDING_LOAN_BALANCE` is the estimated balance for one loan at the
snapshot date. It starts with the original principal, subtracts principal
repaid to date, adds interest accrued since origination, and subtracts
amounts written off:

```text
outstanding balance
  = original principal
  - cumulative principal paid
  + accrued interest
  - written-off amount
```

The calculation is performed per loan and rounded to two decimal places.

## How the calculation is built

The daily process first identifies the account snapshot and extracts posted
payments through the as-of date. Payments are grouped by loan so that
principal paid and written-off amounts can be totaled. For each loan, the
process calculates accrued interest from original principal, annual interest
rate, and the number of days from origination to the snapshot date. It then
combines those amounts into the outstanding balance, adds borrower, product,
and branch descriptions, and loads the result into the mart.

## Data freshness and as-of-date behavior

This is a daily batch flow. `BATCH_DATE` selects the account snapshot, while
`AS_OF_DATE` limits payment activity and controls effective branch reference
data. The mart load uses `UPSERT` by `LOAN_ID`, so the daily record for a loan
updates the corresponding mart row rather than creating a second row for the
same key.

## Caveats and synthetic-data limitations

- This is a synthetic estate created for lineage and impact-analysis
  demonstration. It is not customer data and should not be treated as a
  production calculation specification without business validation.
- The documentation is based on static checked-in artifacts only. No live
  database, Ab Initio runtime, or scheduler execution was used.
- The CDC branch produces a loan-account change/status output, but the
  balance calculation reads the account extract snapshot directly. CDC is
  therefore not part of the observed value path to the balance.
- `LOAN_DISBURSEMENT` and the Teradata `RATE_INDEX` reference table are not
  connected to the balance path in this estate.
- The repository contains a small deterministic sample, not a
  production-volume or statistically representative portfolio.
- The checked-in artifacts imply a date-format normalization between the
  account input and snapshot layout, but do not express that normalization
  explicitly in the XFR.

## Technical appendix: business term to source lineage

| Business term | Mart column | Ultimate source column(s) |
|---|---|---|
| Loan identifier | `LOAN_ID` | `ORACLE_LOAN_SERVICING.LOAN_ACCOUNT.LOAN_ID` |
| Borrower identifier | `BORROWER_ID` | `ORACLE_LOAN_SERVICING.LOAN_ACCOUNT.BORROWER_ID` |
| Borrower name | `BORROWER_NAME` | `ORACLE_LOAN_SERVICING.BORROWER.BORROWER_NAME` |
| Risk segment | `RISK_SEGMENT` | `ORACLE_LOAN_SERVICING.BORROWER.RISK_SEGMENT` |
| Product code | `PRODUCT_CODE` | `TERADATA_REFERENCE.PRODUCT_DIM.PRODUCT_CODE` |
| Product name | `PRODUCT_NAME` | `TERADATA_REFERENCE.PRODUCT_DIM.PRODUCT_NAME` |
| Branch code | `BRANCH_CODE` | `TERADATA_REFERENCE.BRANCH_DIM.BRANCH_CODE` |
| Branch region | `BRANCH_REGION` | `TERADATA_REFERENCE.BRANCH_DIM.BRANCH_REGION` |
| Original principal | `ORIGINAL_PRINCIPAL` | `ORACLE_LOAN_SERVICING.LOAN_ACCOUNT.ORIGINAL_PRINCIPAL` |
| Cumulative principal paid | `CUMULATIVE_PRINCIPAL_PAID` | `ORACLE_LOAN_SERVICING.PAYMENT_TXN.PRINCIPAL_COMPONENT`, aggregated by `loan_id` |
| Accrued interest | `ACCRUED_INTEREST` | `LOAN_ACCOUNT.ORIGINAL_PRINCIPAL`, `LOAN_ACCOUNT.ANNUAL_INTEREST_RATE`, `LOAN_ACCOUNT.ORIGINATION_DATE`, `LOAN_ACCOUNT.SNAPSHOT_DATE` |
| Written-off amount | `WRITTEN_OFF_AMOUNT` | `ORACLE_LOAN_SERVICING.PAYMENT_TXN.WRITTEN_OFF_AMOUNT`, aggregated by `loan_id` |
| Outstanding loan balance | `OUTSTANDING_LOAN_BALANCE` | Derived from `LOAN_ACCOUNT.ORIGINAL_PRINCIPAL`, payment principal and write-off totals, and accrued-interest inputs |
| Balance as-of date | `BALANCE_AS_OF_DATE` | `ORACLE_LOAN_SERVICING.LOAN_ACCOUNT.SNAPSHOT_DATE` |
| Account status | `ACCOUNT_STATUS` | `ORACLE_LOAN_SERVICING.LOAN_ACCOUNT.ACCOUNT_STATUS` |
