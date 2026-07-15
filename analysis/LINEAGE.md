# Lineage — `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE`

Static, non-invasive, column-level source-to-target lineage for the synthetic
Ab Initio loan-servicing estate. Derived only from checked-in artifacts
(`graphs/*.mp`, `xfr/*.xfr`, `dml/*.dml`, `sql/**`, `psets/*.pset`,
`scripts/*.ksh`, `scheduler/loan_servicing.jil`). No live database, no `air`
runtime, no source artifact modified.

- **Selected attribute:** `TERADATA_DW.LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE`
- **Estate inventory:** 7 graphs · 7 XFR transforms · 10 DML record formats ·
  7 PSETs · 5 Oracle SQL · 2 Teradata SQL · 4 KSH scripts · 1 JIL file.

## 1. Source-to-target narrative

Oracle OLTP (`ORACLE_LOAN_SERVICING`) is extracted into flat staging files,
aggregated and joined through a chain of Ab Initio graphs, enriched with
Teradata reference dimensions, and upserted into the Teradata reporting mart
`TERADATA_DW.LOAN_PORTFOLIO_MART`.

The outstanding balance is a **multi-hop derived** value:

```text
OUTSTANDING_LOAN_BALANCE
  = round( ORIGINAL_PRINCIPAL
         - CUMULATIVE_PRINCIPAL_PAID
         + ACCRUED_INTEREST
         - WRITTEN_OFF_AMOUNT , 2)
```

where

```text
ACCRUED_INTEREST = round( ORIGINAL_PRINCIPAL
                        * ANNUAL_INTEREST_RATE
                        * days_between(ORIGINATION_DATE, SNAPSHOT_DATE)/365.0 , 2)
```

Its inputs originate in two source tables:

- `LOAN_ACCOUNT` (principal, interest rate, origination/snapshot dates) via
  `extract_loan_accounts`.
- `PAYMENT_TXN` (principal component, written-off amount, payment date) via
  `extract_payments` and then summed per loan in `rollup_payments`.

The stages, in execution order:
`extract_loan_accounts` · `extract_payments` · `cdc_loan_balances`* ·
`rollup_payments` · `compute_outstanding_balance` · `enrich_dimensions` ·
`load_loan_portfolio_mart`.

\* `cdc_loan_balances` is an **unconsumed side branch** — see Findings.

## 2. Table-level dependency inventory

| Stage graph | Reads | Writes | Join keys / filters |
|---|---|---|---|
| `extract_loan_accounts` | Oracle `LOAN_ACCOUNT` ⋈ `BORROWER` ⋈ `LOAN_PRODUCT` | `loan_account_snapshot` staging | filter `SNAPSHOT_DATE=:BATCH_DATE`, `ACCOUNT_STATUS IN ('OPEN','DELINQUENT')` |
| `extract_payments` | Oracle `PAYMENT_TXN` | `payment_txn` staging | filter `PAYMENT_DATE<=:AS_OF_DATE`, `PAYMENT_STATUS='POSTED'` |
| `cdc_loan_balances`* | `loan_account_snapshot` (prev + curr) | `loan_account_cdc` (not consumed) | compare-by-key `loan_id` |
| `rollup_payments` | `payment_txn` staging | `payment_rollup` staging | rollup key `loan_id` |
| `compute_outstanding_balance` | `loan_account_snapshot` + `payment_rollup` | `loan_balance_calc` staging | `loan_id` (left_outer: snapshot left, rollup right) |
| `enrich_dimensions` | `loan_balance_calc` + `BORROWER` + `PRODUCT_DIM` + `BRANCH_DIM` | `loan_enriched` (mart-shaped) | `loan_id, borrower_id, product_id, branch_id`; `BRANCH_DIM.EFFECTIVE_DATE<=:AS_OF_DATE` |
| `load_loan_portfolio_mart` | `loan_enriched` | Teradata `LOAN_PORTFOLIO_MART` | UPSERT key `LOAN_ID` |

## 3. Column-level mapping (outstanding balance chain)

| From | To | Graph | Transform | Hop type | Rule / formula |
|---|---|---|---|---|---|
| `LOAN_ACCOUNT.ORIGINAL_PRINCIPAL` [S] | `loan_account_snapshot.original_principal` [I] | extract_loan_accounts | extract_loan_accounts.xfr | direct map | `out.original_principal :: in.original_principal` |
| `LOAN_ACCOUNT.ANNUAL_INTEREST_RATE` [S] | `loan_account_snapshot.annual_interest_rate` [I] | extract_loan_accounts | extract_loan_accounts.xfr | direct map | `:: in.annual_interest_rate` |
| `LOAN_ACCOUNT.ORIGINATION_DATE` [S] | `loan_account_snapshot.origination_date` [I] | extract_loan_accounts | extract_loan_accounts.xfr | direct map | `:: in.origination_date` |
| `LOAN_ACCOUNT.SNAPSHOT_DATE` [S] | `loan_account_snapshot.snapshot_date` [I] | extract_loan_accounts | extract_loan_accounts.xfr | direct map | `:: in.snapshot_date` |
| `PAYMENT_TXN.PRINCIPAL_COMPONENT` [S] | `payment_txn.principal_component` [I] | extract_payments | extract_payments.xfr | direct map | `:: in.principal_component` |
| `PAYMENT_TXN.PAYMENT_DATE` [S] | `payment_txn.payment_date` [I] | extract_payments | extract_payments.xfr | direct map | `:: in.payment_date` |
| `PAYMENT_TXN.WRITTEN_OFF_AMOUNT` [S] | `payment_txn.written_off_amount` [I] | extract_payments | extract_payments.xfr | conditional map | `if (in.payment_status=="POSTED") in.written_off_amount else 0` |
| `payment_txn.{loan_id,principal_component,payment_date}` [I] | `payment_rollup.cumulative_principal_paid` [fx] | rollup_payments | rollup_payments.xfr | aggregation (rollup) | init `:: in.principal_component`; accumulate `:: out + in.principal_component` (SUM by `loan_id`) |
| `payment_txn.{loan_id,written_off_amount}` [I] | `payment_rollup.written_off_amount` [fx] | rollup_payments | rollup_payments.xfr | aggregation (rollup) | SUM by `loan_id` |
| `loan_account_snapshot.original_principal` [I] | `loan_balance_calc.original_principal` [I] | compute_outstanding_balance | compute_outstanding_balance.xfr | direct map | `out.original_principal :: acct.original_principal` |
| `payment_rollup.cumulative_principal_paid` [fx] | `loan_balance_calc.cumulative_principal_paid` [I] | compute_outstanding_balance | compute_outstanding_balance.xfr | direct map | `:: payments.cumulative_principal_paid` |
| `payment_rollup.written_off_amount` [fx] | `loan_balance_calc.written_off_amount` [I] | compute_outstanding_balance | compute_outstanding_balance.xfr | direct map | `:: payments.written_off_amount` |
| `loan_account_snapshot.{original_principal,annual_interest_rate,origination_date,snapshot_date}` [I] | `loan_balance_calc.accrued_interest` [fx] | compute_outstanding_balance | compute_outstanding_balance.xfr | arithmetic derivation | `round(acct.original_principal * acct.annual_interest_rate * (days_between(acct.origination_date, acct.snapshot_date)/365.0), 2)` |
| `loan_balance_calc.{original_principal,cumulative_principal_paid,accrued_interest,written_off_amount}` [fx] | `loan_balance_calc.outstanding_loan_balance` [fx] | compute_outstanding_balance | compute_outstanding_balance.xfr | arithmetic derivation | `round(out.original_principal - out.cumulative_principal_paid + out.accrued_interest - out.written_off_amount, 2)` |
| `loan_balance_calc.outstanding_loan_balance` [fx] | `loan_portfolio_mart.outstanding_loan_balance` [I] | enrich_dimensions | enrich_dimensions.xfr | carry-forward | `:: balance.outstanding_loan_balance` |
| `loan_portfolio_mart.outstanding_loan_balance` [I] | `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` [T] | load_loan_portfolio_mart | load_loan_portfolio_mart.xfr | load (UPSERT) | `:: in.outstanding_loan_balance`; UPSERT on `LOAN_ID` |

**Field-kind legend:** `[S]` source column · `[I]` intermediate/carried field ·
`[fx]` derived/aggregated field · `[T]` target mart column · `[P]` runtime
parameter (kept out of the column graph — see below).

**Runtime parameters (not lineage):** `AS_OF_DATE`, `BATCH_DATE`, `ENVIRONMENT`,
`AI_STAGING_DIR`, `LOAD_MODE`, `TARGET_TABLE`. These are PSET metadata that
control filtering, staging paths, and load behavior, not column derivations.

## 4. Mermaid dataflow diagram

```mermaid
flowchart TD
  %% source columns
  A1["[S] LOAN_ACCOUNT.ORIGINAL_PRINCIPAL"]
  A2["[S] LOAN_ACCOUNT.ANNUAL_INTEREST_RATE"]
  A3["[S] LOAN_ACCOUNT.ORIGINATION_DATE"]
  A4["[S] LOAN_ACCOUNT.SNAPSHOT_DATE"]
  P1["[S] PAYMENT_TXN.PRINCIPAL_COMPONENT"]
  P2["[S] PAYMENT_TXN.PAYMENT_DATE"]
  P3["[S] PAYMENT_TXN.WRITTEN_OFF_AMOUNT"]

  %% extract stage
  S1["[I] loan_account_snapshot.original_principal"]
  S2["[I] loan_account_snapshot.annual_interest_rate"]
  S3["[I] loan_account_snapshot.origination_date"]
  S4["[I] loan_account_snapshot.snapshot_date"]
  T1["[I] payment_txn.principal_component"]
  T2["[I] payment_txn.payment_date"]
  T3["[I] payment_txn.written_off_amount"]

  %% rollup stage
  R1["[fx] payment_rollup.cumulative_principal_paid (SUM)"]
  R2["[fx] payment_rollup.written_off_amount (SUM)"]

  %% compute stage
  B0["[I] loan_balance_calc.original_principal"]
  B1["[I] loan_balance_calc.cumulative_principal_paid"]
  B2["[I] loan_balance_calc.written_off_amount"]
  B3["[fx] loan_balance_calc.accrued_interest"]
  B4["[fx] loan_balance_calc.outstanding_loan_balance"]

  %% enrich + load
  E1["[I] loan_portfolio_mart.outstanding_loan_balance"]
  M1["[T] LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE"]

  A1 -->|"extract_loan_accounts"| S1
  A2 -->|"extract_loan_accounts"| S2
  A3 -->|"extract_loan_accounts"| S3
  A4 -->|"extract_loan_accounts"| S4
  P1 -->|"extract_payments"| T1
  P2 -->|"extract_payments"| T2
  P3 -->|"extract_payments (conditional)"| T3

  T1 -->|"rollup_payments SUM"| R1
  T2 -->|"rollup_payments"| R1
  T3 -->|"rollup_payments SUM"| R2

  S1 -->|"compute (acct)"| B0
  R1 -->|"compute (payments)"| B1
  R2 -->|"compute (payments)"| B2
  S1 -->|"compute accrued_interest"| B3
  S2 -->|"compute accrued_interest"| B3
  S3 -->|"compute accrued_interest"| B3
  S4 -->|"compute accrued_interest"| B3

  B0 -->|"minus"| B4
  B1 -->|"minus"| B4
  B3 -->|"plus"| B4
  B2 -->|"minus"| B4

  B4 -->|"enrich_dimensions carry"| E1
  E1 -->|"load UPSERT"| M1
```

## 5. Findings

| ID | Severity | Finding |
|---|---|---|
| CDC-SIDE-BRANCH | info | `cdc_loan_balances` output (`loan_account_cdc`) is not consumed; `compute_outstanding_balance` reads the extract snapshot path, not the CDC output. JIL dependency is orchestration-only. |
| CDC-DANGLING-FIELD | warning | `xfr/cdc_loan_balances.xfr` references `new.as_of_date`/`old.as_of_date`, absent from its `dml/loan_account_snapshot.dml` record (which has `snapshot_date`). Dangling reference in the side branch. |
| DML-LABEL-INCONSISTENCY | warning | `extract_loan_accounts` labels its `INPUT_TABLE` with `dml/loan_account_snapshot.dml` but the `REFORMAT` input is `dml/loan_account.dml`. The XFR reads base `in.*` account fields; the INPUT_TABLE label is inconsistent. |
| DROPPED-RESOURCED-DIMS | info | `extract_loan_accounts` SQL selects borrower/product attributes the XFR drops; they are re-sourced later in `enrich_dimensions`. No lineage edge recorded for the dropped columns. |
| JOIN-ALIAS-BY-PORT | info | `compute_outstanding_balance` XFR aliases `acct.*`/`payments.*` bind positionally to JOIN inputs (left=snapshot→`acct`, right=rollup→`payments`). |
| LEFT-OUTER-NULLS | info | `compute_outstanding_balance` uses `left_outer` on `loan_id`; loans without posted payments produce null rollup fields with no explicit null handling in the XFR. |
| UNCONSUMED-DISBURSEMENTS | info | `sql/oracle/extract_disbursements.sql` + `dml/loan_disbursement.dml` exist but no graph reads `LOAN_DISBURSEMENT`. |
| UNUSED-ROLLUP-FIELDS | info | `rollup_payments` also emits `cumulative_interest_paid` and `payment_as_of_date`, not consumed by the balance calculation. |
| RATE-INDEX-UNUSED | info | Teradata `RATE_INDEX` is defined but read by no graph. |

**SQL reconciliation:** all embedded `sql = << >>` blocks match their `sql_file`
companions (`extract_loan_accounts`, `extract_payments`, `enrich_dimensions`
borrower/product/branch reads). `load_loan_portfolio_mart` has no `sql_file`
companion; its `INSERT` target-column list matches `dml/loan_portfolio_mart.dml`.

## 6. GATE 1 — answer-key validation

```text
$ python tools/validate_expected_lineage.py
expected lineage answer key is structurally valid

$ python analysis/verify_against_answer_key.py
GATE 1 PASS: 7 source nodes and 6 answer-key hops reproduced.
```

The generated chain reproduces all **7 source nodes** and all **6 hops** of
`expected/outstanding_loan_balance_lineage.json` (two rollup outputs,
`accrued_interest`, `outstanding_loan_balance`, enrich carry, load) with
matching `graph` / `transform` / `stage_column`. **No answer key was modified.**

## 7. Browser verification (GATE 2)

The interactive lineage graph (`analysis/lineage_viz.html`) was opened from
`file://` and every source node and hop clicked in order, with each detail panel
confirmed against `LINEAGE.json` / the answer key. See
[`BROWSER_TEST.md`](BROWSER_TEST.md) and the screen recording under
`analysis/browser_test/` for the PASS record.
