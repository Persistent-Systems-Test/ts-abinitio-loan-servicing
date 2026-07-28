# Lineage — `TERADATA_DW.LOAN_PORTFOLIO_MART.INTEREST_RATE`

Target attribute: `TERADATA_DW.LOAN_PORTFOLIO_MART.INTEREST_RATE` `DECIMAL(7,5)`
Change analyzed: **add** the mart column, sourced from Oracle
`LOAN_ACCOUNT.ANNUAL_INTEREST_RATE` (implemented on this branch).
Method: static analysis of the checked-in graph, transform, record-layout and SQL
exports. No database connection and no Ab Initio runtime were used.

## Source-to-target narrative

The reporting mart exposes the account's contractual annual interest rate next to
its outstanding balance. The rate is **not** newly extracted: the Oracle
extraction already selects `LOAN_ACCOUNT.ANNUAL_INTEREST_RATE`, because the same
column drives the accrued-interest term of `OUTSTANDING_LOAN_BALANCE`. What was
missing were the last three hops — the rate was consumed inside the balance
arithmetic and then dropped, never surviving into the mart record.

1. `extract_loan_accounts` reads `LOAN_ACCOUNT` (joined to `BORROWER` and
   `LOAN_PRODUCT`) filtered on `SNAPSHOT_DATE = :BATCH_DATE` and
   `ACCOUNT_STATUS IN ('OPEN','DELINQUENT')`, and `xfr/extract_loan_accounts.xfr`
   stages the rate as `loan_account_snapshot.annual_interest_rate`.
2. `compute_outstanding_balance` left-outer-joins the account snapshot (`acct`
   port) to `payment_rollup` (`payments` port) on `loan_id`. Its reformat now also
   carries the rate through as `loan_balance_calc.annual_interest_rate`, in
   addition to using it inside the `accrued_interest` expression.
3. `enrich_dimensions` joins the balance record to borrower, product and branch
   dimensions and renames the stage field into the mart-shaped field
   `loan_portfolio_mart.interest_rate`.
4. `load_loan_portfolio_mart` UPSERTs the enriched record into
   `TERADATA_DW.LOAN_PORTFOLIO_MART` on `LOAN_ID`, mapping
   `interest_rate → INTEREST_RATE`.

`cdc_loan_balances` also carries `annual_interest_rate`, but its output file is
consumed by no downstream graph, so it is not part of this chain.

## Table-level inventory

| Stage | Graph | Input | Output |
|---|---|---|---|
| Extract | `extract_loan_accounts` | Oracle `LOAN_ACCOUNT`, `BORROWER`, `LOAN_PRODUCT` | `loan_account_snapshot` staging file |
| Compute | `compute_outstanding_balance` | `loan_account_snapshot`, `payment_rollup` | `loan_balance_calc` staging file |
| Enrich | `enrich_dimensions` | `loan_balance_calc`, Oracle `BORROWER`, Teradata `PRODUCT_DIM`, `BRANCH_DIM` | `loan_portfolio_mart` enriched file |
| Load | `load_loan_portfolio_mart` | `loan_portfolio_mart` enriched file | Teradata `LOAN_PORTFOLIO_MART` (UPSERT on `LOAN_ID`) |
| Side branch (not consumed) | `cdc_loan_balances` | two `loan_account_snapshot` files | `loan_account_cdc` file |

## Column-level mapping

| # | From | To | Graph | Transform | Hop type | Rule |
|---|---|---|---|---|---|---|
| 1 | `LOAN_ACCOUNT.ANNUAL_INTEREST_RATE` | `loan_account_snapshot.annual_interest_rate` | `extract_loan_accounts` | `xfr/extract_loan_accounts.xfr` | direct map | `out.annual_interest_rate :: in.annual_interest_rate;` |
| 2 | `loan_account_snapshot.annual_interest_rate` | `loan_balance_calc.annual_interest_rate` | `compute_outstanding_balance` | `xfr/compute_outstanding_balance.xfr` | direct map | `out.annual_interest_rate :: acct.annual_interest_rate;` |
| 3 | `loan_balance_calc.annual_interest_rate` | `loan_portfolio_mart.interest_rate` | `enrich_dimensions` | `xfr/enrich_dimensions.xfr` | carry-forward | `out.interest_rate :: balance.annual_interest_rate;` |
| 4 | `loan_portfolio_mart.interest_rate` | `LOAN_PORTFOLIO_MART.INTEREST_RATE` | `load_loan_portfolio_mart` | `xfr/load_loan_portfolio_mart.xfr` | load (UPSERT) | `out.interest_rate :: in.interest_rate;` |

No arithmetic is applied at any hop: the mart value equals the OLTP value, so the
column is value-preserving from source to mart.

## Diagram

```mermaid
flowchart TD
  src["[S] ORACLE LOAN_ACCOUNT.ANNUAL_INTEREST_RATE (NUMBER(7,5))"]
  stage1["[I] loan_account_snapshot.annual_interest_rate"]
  stage2["[I] loan_balance_calc.annual_interest_rate"]
  stage3["[I] loan_portfolio_mart.interest_rate"]
  target["[T] TERADATA_DW.LOAN_PORTFOLIO_MART.INTEREST_RATE (DECIMAL(7,5))"]
  accrued["[fx] loan_balance_calc.accrued_interest (existing consumer)"]
  balance["[T] LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE (existing)"]
  batch["[P] BATCH_DATE / AS_OF_DATE (PSET runtime parameters)"]

  src -->|"extract_loan_accounts / xfr/extract_loan_accounts.xfr : direct map"| stage1
  stage1 -->|"compute_outstanding_balance / xfr/compute_outstanding_balance.xfr : direct map"| stage2
  stage2 -->|"enrich_dimensions / xfr/enrich_dimensions.xfr : carry-forward"| stage3
  stage3 -->|"load_loan_portfolio_mart / xfr/load_loan_portfolio_mart.xfr : load (UPSERT)"| target
  stage1 -->|"compute_outstanding_balance : arithmetic derivation"| accrued
  accrued -->|"existing balance chain"| balance
  batch -.->|"runtime metadata, not lineage"| stage1
```

Legend: `[S]` source column · `[I]` intermediate stage field · `[fx]` derived
field · `[T]` target mart column · `[P]` runtime parameter.

## Findings

| # | Finding | Evidence | Severity |
|---|---|---|---|
| 1 | The rate was already staged and already consumed by the balance formula; only the compute→enrich→load carry and the target DDL/DML were missing. | `xfr/extract_loan_accounts.xfr`, `xfr/compute_outstanding_balance.xfr` | informational |
| 2 | `PRODUCT_DIM.DEFAULT_INTEREST_RATE` is read by `enrich_dimensions` and is a plausible but **wrong** source: it is the product-level default, not the account's contractual rate. | `graphs/enrich_dimensions.mp`, `sql/teradata/read_reference_dimensions.sql` | important |
| 3 | `cdc_loan_balances` output feeds no downstream graph, and its XFR reads `new.as_of_date`, which `dml/loan_account_snapshot.dml` does not define. | `graphs/cdc_loan_balances.mp`, `xfr/cdc_loan_balances.xfr` | pre-existing defect (untouched) |
| 4 | `extract_loan_accounts` labels its `INPUT_TABLE` with `dml/loan_account_snapshot.dml` while the REFORMAT input is `dml/loan_account.dml`. | `graphs/extract_loan_accounts.mp` | pre-existing inconsistency (untouched) |
| 5 | The extraction SELECT emits borrower/product columns the XFR drops; those dimensions are re-sourced in `enrich_dimensions`. No lineage edge exists for them out of the extract. | `sql/oracle/extract_loan_accounts.sql`, `xfr/extract_loan_accounts.xfr` | informational |
| 6 | The mart record layout has no `.dat` sample, so no sample data required updating for the two new fields. | `data/sample/` | informational |

## GATE 1 result

```text
$ python tools/validate_expected_lineage.py
expected lineage answer key is structurally valid

$ python analysis/verify_lineage_self_check.py
PASS: 4 hops and 1 source node(s) for TERADATA_DW.LOAN_PORTFOLIO_MART.INTEREST_RATE resolve to real artifacts; answer key unchanged
```

`expected/outstanding_loan_balance_lineage.json` targets
`OUTSTANDING_LOAN_BALANCE`, so it is **not** an answer key for this attribute.
Skipped answer-key checks: the 7-source-node and 6-hop reproduction diff. In
their place, `analysis/verify_lineage_self_check.py` performs the equivalent
structural check — every graph/transform/DML/SQL reference resolves, every hop
rule appears verbatim in its transform, every stage column exists in its record
layout, the chain is connected with no dangling nodes, the terminal column exists
in the mart DDL and in both lists of the load INSERT, and the answer key itself
is unmodified and still valid. The answer key was **not** edited.

Because the existing `OUTSTANDING_LOAN_BALANCE` chain is untouched by this
change, the answer key continues to describe it exactly: the added
`loan_balance_calc.annual_interest_rate` field is an extra carry, not a change to
any hop the key records.

## Browser-test summary

`analysis/lineage_viz.html` renders the four hops plus the shared
accrued-interest branch. Every source node and every hop was clicked and each
detail panel checked against `analysis/LINEAGE.json`; the click-through was screen
recorded. Result: **PASS** — see `analysis/BROWSER_TEST.md`.
