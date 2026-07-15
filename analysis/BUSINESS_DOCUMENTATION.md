# Outstanding loan balance: business documentation

## What the mart represents

`LOAN_PORTFOLIO_MART` is a reporting-ready view of loans. It brings together
loan account status and financial measures with borrower, product, and branch
descriptive information so that BFSI users can monitor portfolios, servicing
activity, and balances as of a reporting date.

## Business meaning of the fields

- **Loan identity and status:** identify the account and indicate whether it
  is open, delinquent, or in another servicing status.
- **Borrower fields:** describe the borrower associated with the loan, such as
  a name, postal information, or risk segment.
- **Product fields:** describe the loan product and its product-level
  characteristics.
- **Branch fields:** identify the servicing or originating branch.
- **Original principal:** the principal amount established when the loan was
  originated, before principal repayments and write-offs.
- **Payment fields:** describe posted payment activity. The principal portion
  of payments reduces the amount of principal still owed.
- **Write-off amount:** principal or balance amount recognized as written off
  for servicing and accounting purposes; it reduces the reported balance in
  this calculation.
- **Accrued interest:** interest accumulated from origination through the
  snapshot date using the annual rate and elapsed days.
- **Outstanding loan balance:** the calculated amount remaining for the loan
  after considering original principal, principal repaid, accrued interest,
  and written-off amounts.

## How the balance is calculated

In plain language, the process starts with the original principal. It subtracts
principal repaid through posted payments, adds interest accrued since
origination, and subtracts amounts written off:

**Outstanding balance = original principal − principal repaid + accrued
interest − written-off amounts**

Accrued interest is calculated as:

**principal × annual interest rate × days since origination ÷ 365**

The calculated amounts are rounded as specified by the processing rules. A
payment rollup groups posted payment activity by loan before the balance is
calculated.

## Data freshness and as-of-date behavior

Payment extraction includes posted payments through the runtime `AS_OF_DATE`.
Account extraction uses the account snapshot for `BATCH_DATE`. Dimension
enrichment includes branch records effective on or before `AS_OF_DATE`. Thus a
mart row represents the available account and payment information for those
runtime dates, not necessarily a real-time view. The final mart load is an
UPSERT keyed by loan ID.

## Synthetic-data caveats

This estate is synthetic and intended for demonstration. It does not
represent a live lender, customer, production policy, or regulatory
calculation. No live database is queried. Data completeness, timing,
rounding, delinquency policy, and write-off treatment should be confirmed
before applying the narrative to a production process.

## Appendix: technical mapping

| Business concept | Technical table/column |
|---|---|
| Reporting mart | `TERADATA_DW.LOAN_PORTFOLIO_MART` |
| Target balance | `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` |
| Original principal | `LOAN_ACCOUNT.ORIGINAL_PRINCIPAL` → `loan_account_snapshot.original_principal` |
| Principal paid | `PAYMENT_TXN.PRINCIPAL_COMPONENT` → `payment_txn.principal_component` → `payment_rollup.cumulative_principal_paid` |
| Payment date | `PAYMENT_TXN.PAYMENT_DATE` → `payment_txn.payment_date` |
| Written-off amount | `PAYMENT_TXN.WRITTEN_OFF_AMOUNT` → `payment_txn.written_off_amount` → `payment_rollup.written_off_amount` |
| Annual interest rate | `LOAN_ACCOUNT.ANNUAL_INTEREST_RATE` → `loan_account_snapshot.annual_interest_rate` |
| Origination date | `LOAN_ACCOUNT.ORIGINATION_DATE` → `loan_account_snapshot.origination_date` |
| Snapshot date | `LOAN_ACCOUNT.SNAPSHOT_DATE` → `loan_account_snapshot.snapshot_date` |
| Accrued interest | `loan_balance_calc.accrued_interest` |
| Calculated balance | `loan_balance_calc.outstanding_loan_balance` |
| Enriched balance | `loan_portfolio_mart.outstanding_loan_balance` |
