# Business Documentation — Loan Portfolio Mart

*Audience: non-technical BFSI stakeholders (portfolio, risk, finance, and
reporting teams). Plain-language explanation of what the reporting mart holds
and how the outstanding loan balance is calculated. A technical mapping
appendix follows for analysts and engineers.*

> This estate is **synthetic** — it contains no real customers, accounts, or
> money. All names, amounts, and dates are illustrative and for demonstration
> only.

## What is the Loan Portfolio Mart?

`LOAN_PORTFOLIO_MART` is the single reporting table that gives one row per loan
account, as of a chosen business date. It combines:

- **Who** holds the loan — borrower identity and risk segment.
- **What** product it is — product code, name, category.
- **Where** it is booked — branch code and region.
- **How much** is involved — original principal, principal repaid, accrued
  interest, written-off amount, and the headline **outstanding loan balance**.
- **When** — the balance as-of date and the account status.

It is refreshed by a daily pipeline that reads the operational loan-servicing
system (Oracle), summarizes payments, calculates balances, adds reference
information, and loads the result into the Teradata reporting warehouse.

## What the key fields mean

| Field | Plain-language meaning |
|---|---|
| **Borrower name / risk segment** | The customer and their assigned risk tier. |
| **Product code / name** | The loan product the account belongs to. |
| **Branch code / region** | The branch that owns the loan and its region. |
| **Original principal** | The amount originally lent when the loan was opened. |
| **Cumulative principal paid** | Total principal the borrower has repaid so far (summed across all posted payments). |
| **Accrued interest** | Interest built up on the loan from origination up to the as-of date, based on the loan's interest rate. |
| **Written-off amount** | Principal the institution has written off (does not expect to recover). |
| **Outstanding loan balance** | The headline figure: what the borrower still effectively owes as of the reporting date. |
| **Balance as-of date** | The business date the balance reflects. |
| **Account status** | Whether the loan is open, delinquent, etc. |

## The business meaning of **Outstanding Loan Balance**

The outstanding loan balance answers: *"As of today's reporting date, how much
does this loan still represent on our books?"* It is the amount originally lent,
reduced by what has been repaid and written off, and increased by the interest
that has accrued but not yet been settled.

### How it is calculated (plain language)

```text
Outstanding loan balance =
      Original principal            (what we lent)
    − Cumulative principal paid     (what the borrower has repaid)
    + Accrued interest              (interest built up to the as-of date)
    − Written-off amount            (principal we've written off)
```

- **Cumulative principal paid** is the sum of the principal portion of every
  *posted* payment on the loan.
- **Accrued interest** is estimated as
  `original principal × annual interest rate × (days from origination to the
  as-of date ÷ 365)` — a simple day-count accrual on a 365-day-year basis.
- The result is rounded to 2 decimal places (currency).

### A simple worked example

A loan of **100,000.00** at **10%** annual interest, originated **180 days**
before the reporting date, on which the borrower has repaid **15,000.00** of
principal and had **0.00** written off:

```text
Accrued interest      = 100,000.00 × 0.10 × (180 / 365)  ≈ 4,931.51
Outstanding balance   = 100,000.00 − 15,000.00 + 4,931.51 − 0.00
                      ≈ 89,931.51
```

## Data freshness / as-of-date behavior

- The pipeline runs **daily** as an orchestrated batch (AutoSys box
  `BOX_LOAN_SERVICING_DAILY`).
- Loans are captured for a **batch/snapshot date**; only accounts that are
  **OPEN or DELINQUENT** on that date are included.
- Payments are included up to the **as-of date** and only if their status is
  **POSTED**; pending/unposted payments do not affect the balance.
- Branch reference information is taken as effective on/before the as-of date.
- The mart is loaded as an **UPSERT** keyed by loan — each daily run refreshes
  the existing row for a loan or inserts a new one.

## Important caveats

- **Synthetic data.** No real customers or monetary values; figures are for
  demonstration.
- **Simplified interest.** Accrued interest uses a straight-line 365-day
  day-count, not a full amortization schedule or compounding.
- **Posted payments only.** Payments not marked POSTED are excluded, by design.
- **Loans with no payments.** The payment summary is joined with a left-outer
  join; a loan with no posted payments has no repayment summary, and repayment
  fields should be read as zero for balance purposes.
- **Change-tracking branch is informational.** A daily change-detection (CDC)
  step exists but does **not** feed the reported balance; it is a side branch.
- **Not in the balance.** Disbursement records and a market rate-index table
  exist in the estate but are not used in the outstanding-balance calculation.

## Technical appendix — business term to source mapping

| Business term | Mart column | Ultimate source | Derivation |
|---|---|---|---|
| Original principal | `LOAN_PORTFOLIO_MART.ORIGINAL_PRINCIPAL` | `LOAN_ACCOUNT.ORIGINAL_PRINCIPAL` | direct carry |
| Cumulative principal paid | `LOAN_PORTFOLIO_MART.CUMULATIVE_PRINCIPAL_PAID` | `PAYMENT_TXN.PRINCIPAL_COMPONENT` | SUM per loan (`rollup_payments`) |
| Accrued interest | `LOAN_PORTFOLIO_MART.ACCRUED_INTEREST` | `LOAN_ACCOUNT.ORIGINAL_PRINCIPAL`, `ANNUAL_INTEREST_RATE`, `ORIGINATION_DATE`, `SNAPSHOT_DATE` | `principal × rate × days/365` |
| Written-off amount | `LOAN_PORTFOLIO_MART.WRITTEN_OFF_AMOUNT` | `PAYMENT_TXN.WRITTEN_OFF_AMOUNT` | SUM per loan (`rollup_payments`) |
| **Outstanding loan balance** | `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` | all of the above | `orig − cum_principal + accrued − written_off` (`compute_outstanding_balance`) |
| Borrower name / risk | `BORROWER_NAME`, `RISK_SEGMENT` | `BORROWER` | enrichment join |
| Product code / name | `PRODUCT_CODE`, `PRODUCT_NAME` | `PRODUCT_DIM` | enrichment join |
| Branch code / region | `BRANCH_CODE`, `BRANCH_REGION` | `BRANCH_DIM` | enrichment join |
| Balance as-of date | `BALANCE_AS_OF_DATE` | `LOAN_ACCOUNT.SNAPSHOT_DATE` | direct carry |
| Account status | `ACCOUNT_STATUS` | `LOAN_ACCOUNT.ACCOUNT_STATUS` | direct carry |

Pipeline stages (execution order): `extract_loan_accounts` → `extract_payments`
→ `cdc_loan_balances`\* → `rollup_payments` → `compute_outstanding_balance` →
`enrich_dimensions` → `load_loan_portfolio_mart`.  \*informational side branch.

Full column-level lineage is in [`LINEAGE.md`](LINEAGE.md) /
[`LINEAGE.json`](LINEAGE.json); schema-change impact is in
[`IMPACT_ANALYSIS.md`](IMPACT_ANALYSIS.md).
