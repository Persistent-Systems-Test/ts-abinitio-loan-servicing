# Column-Level Lineage — `LOAN_PORTFOLIO_MART.ACCRUED_INTEREST`

**Target attribute:** `TERADATA_DW.LOAN_PORTFOLIO_MART.ACCRUED_INTEREST` (`DECIMAL(15,2)`)
**Analysis type:** static, source-artifact-only. No live Oracle/Teradata connection, no `air`/Ab Initio runtime, no shell/scheduler execution, no source artifact modified.
**Repository:** `Persistent-Systems-Test/ts-abinitio-loan-servicing`
**Derivation type:** arithmetic derivation — simple interest on a 365-day basis (no compounding).

## 1. Source-to-target narrative

`ACCRUED_INTEREST` is a **derived** mart column. It is computed once, in the
`compute_outstanding_balance` graph, from four `LOAN_ACCOUNT` source columns and
then carried unchanged to the Teradata mart.

1. **Extract** — `extract_loan_accounts` reads Oracle `LOAN_ACCOUNT` and reformats
   the four inputs (`ORIGINAL_PRINCIPAL`, `ANNUAL_INTEREST_RATE`,
   `ORIGINATION_DATE`, `SNAPSHOT_DATE`) into `loan_account_snapshot` via direct maps
   (`xfr/extract_loan_accounts.xfr`).
2. **Compute** — `compute_outstanding_balance` left-outer-joins the account snapshot
   to the payment rollup on `loan_id`, then `xfr/compute_outstanding_balance.xfr`
   derives `loan_balance_calc.accrued_interest` with:

   ```text
   out.accrued_interest :: round(
       acct.original_principal
       * acct.annual_interest_rate
       * (days_between(acct.origination_date, acct.snapshot_date) / 365.0), 2);
   ```

   The expression references **only** `acct.*` (the account-snapshot join port). No
   `payments.*` (payment_rollup) field participates.
3. **Enrich** — `enrich_dimensions` carries the value forward unchanged:
   `out.accrued_interest :: balance.accrued_interest;`
   (`xfr/enrich_dimensions.xfr`), producing `loan_portfolio_mart.accrued_interest`.
4. **Load** — `load_loan_portfolio_mart` UPSERTs it into
   `TERADATA_DW.LOAN_PORTFOLIO_MART.ACCRUED_INTEREST`
   (`out.accrued_interest :: in.accrued_interest;`, `xfr/load_loan_portfolio_mart.xfr`).

**Source columns:** 4 (all from `LOAN_ACCOUNT`). **Column-level hops:** 7
(4 extract direct maps + 1 arithmetic derivation + 1 carry-forward + 1 load).

## 2. Table-level dependency inventory

| Stage | Graph (`.mp`) | Input | Output | Transform (`.xfr`) | On path? |
|---|---|---|---|---|---|
| Extract | `graphs/extract_loan_accounts.mp` | Oracle `LOAN_ACCOUNT` (via `sql/oracle/extract_loan_accounts.sql`) | `loan_account_snapshot` file | `xfr/extract_loan_accounts.xfr` | Yes |
| Compute | `graphs/compute_outstanding_balance.mp` | `loan_account_snapshot` + `payment_rollup` (JOIN `loan_id`, left_outer) | `loan_balance_calc` file | `xfr/compute_outstanding_balance.xfr` | Yes |
| Enrich | `graphs/enrich_dimensions.mp` | `loan_balance_calc` + BORROWER/PRODUCT_DIM/BRANCH_DIM | `loan_portfolio_mart` file | `xfr/enrich_dimensions.xfr` | Yes |
| Load | `graphs/load_loan_portfolio_mart.mp` | `loan_portfolio_mart` file | `TERADATA_DW.LOAN_PORTFOLIO_MART` (UPSERT, key `LOAN_ID`) | `xfr/load_loan_portfolio_mart.xfr` | Yes |
| Payment extract | `graphs/extract_payments.mp` | Oracle `PAYMENT_TXN` | `payment_txn` file | `xfr/extract_payments.xfr` | No |
| Payment rollup | `graphs/rollup_payments.mp` | `payment_txn` file | `payment_rollup` file | `xfr/rollup_payments.xfr` | No |
| CDC | `graphs/cdc_loan_balances.mp` | snapshot | (unconsumed) | `xfr/cdc_loan_balances.xfr` | No (side branch) |

Referenced DML layouts: `dml/loan_account.dml`, `dml/loan_account_snapshot.dml`,
`dml/loan_balance_calc.dml`, `dml/loan_portfolio_mart.dml`.
Referenced DDL: `sql/oracle/loan_servicing_schema.sql` (`LOAN_ACCOUNT`),
`sql/teradata/reference_and_mart.sql` (`LOAN_PORTFOLIO_MART`).

## 3. Column-level mapping table

| # | From | To | Graph | Transform | Hop type | Expression |
|---|---|---|---|---|---|---|
| 1 | `LOAN_ACCOUNT.ORIGINAL_PRINCIPAL` | `loan_account_snapshot.original_principal` | `extract_loan_accounts` | `xfr/extract_loan_accounts.xfr` | direct map | `out.original_principal :: in.original_principal;` |
| 2 | `LOAN_ACCOUNT.ANNUAL_INTEREST_RATE` | `loan_account_snapshot.annual_interest_rate` | `extract_loan_accounts` | `xfr/extract_loan_accounts.xfr` | direct map | `out.annual_interest_rate :: in.annual_interest_rate;` |
| 3 | `LOAN_ACCOUNT.ORIGINATION_DATE` | `loan_account_snapshot.origination_date` | `extract_loan_accounts` | `xfr/extract_loan_accounts.xfr` | direct map | `out.origination_date :: in.origination_date;` |
| 4 | `LOAN_ACCOUNT.SNAPSHOT_DATE` | `loan_account_snapshot.snapshot_date` | `extract_loan_accounts` | `xfr/extract_loan_accounts.xfr` | direct map | `out.snapshot_date :: in.snapshot_date;` |
| 5 | `loan_account_snapshot.{original_principal, annual_interest_rate, origination_date, snapshot_date}` | `loan_balance_calc.accrued_interest` | `compute_outstanding_balance` | `xfr/compute_outstanding_balance.xfr` | **arithmetic derivation** | `out.accrued_interest :: round(acct.original_principal * acct.annual_interest_rate * (days_between(acct.origination_date, acct.snapshot_date) / 365.0), 2);` |
| 6 | `loan_balance_calc.accrued_interest` | `loan_portfolio_mart.accrued_interest` | `enrich_dimensions` | `xfr/enrich_dimensions.xfr` | carry-forward | `out.accrued_interest :: balance.accrued_interest;` |
| 7 | `loan_portfolio_mart.accrued_interest` | `LOAN_PORTFOLIO_MART.ACCRUED_INTEREST` | `load_loan_portfolio_mart` | `xfr/load_loan_portfolio_mart.xfr` | load (UPSERT) | `out.accrued_interest :: in.accrued_interest;` |

**Join-alias resolution:** in `compute_outstanding_balance`, `acct.*` binds to the
`account_snapshot_input` (left) port of `join_account_payments`; `payments.*` binds
to the `payment_rollup_input` (right) port. Only `acct.*` feeds hop 5. In
`enrich_dimensions`, `balance.*` binds to the `balance_input` port (link
`balance_input.out -> enrich_join.balance`).

## 4. Dataflow (Mermaid)

```mermaid
flowchart TD
  subgraph ORACLE["ORACLE_LOAN_SERVICING"]
    OP["[S] LOAN_ACCOUNT.ORIGINAL_PRINCIPAL"]
    AR["[S] LOAN_ACCOUNT.ANNUAL_INTEREST_RATE"]
    OD["[S] LOAN_ACCOUNT.ORIGINATION_DATE"]
    SD["[S] LOAN_ACCOUNT.SNAPSHOT_DATE"]
  end
  subgraph SNAP["loan_account_snapshot (extract_loan_accounts)"]
    SOP["[I] snapshot.original_principal"]
    SAR["[I] snapshot.annual_interest_rate"]
    SOD["[I] snapshot.origination_date"]
    SSD["[I] snapshot.snapshot_date"]
  end
  AI["[fx] loan_balance_calc.accrued_interest (compute_outstanding_balance)"]
  MI["[I] loan_portfolio_mart.accrued_interest (enrich_dimensions)"]
  T["[T] LOAN_PORTFOLIO_MART.ACCRUED_INTEREST (load_loan_portfolio_mart, UPSERT)"]

  OP -->|"direct map"| SOP
  AR -->|"direct map"| SAR
  OD -->|"direct map"| SOD
  SD -->|"direct map"| SSD
  SOP -->|"arithmetic: P*r*days/365"| AI
  SAR -->|"arithmetic"| AI
  SOD -->|"days_between start"| AI
  SSD -->|"days_between end"| AI
  AI -->|"carry-forward"| MI
  MI -->|"load UPSERT"| T
```

Field-kind legend: `[S]` source column · `[I]` intermediate/staged field ·
`[fx]` derived (formula) field · `[T]` target mart column · `[P]` runtime parameter.

## 5. Field-kind classification

- **Source columns** (`[S]`): `LOAN_ACCOUNT.ORIGINAL_PRINCIPAL`,
  `ANNUAL_INTEREST_RATE`, `ORIGINATION_DATE`, `SNAPSHOT_DATE`.
- **Intermediate fields** (`[I]`): `loan_account_snapshot.*` (the four above),
  `loan_portfolio_mart.accrued_interest`.
- **Derived field** (`[fx]`): `loan_balance_calc.accrued_interest` (formula, hop 5).
- **Target** (`[T]`): `TERADATA_DW.LOAN_PORTFOLIO_MART.ACCRUED_INTEREST`.
- **Runtime parameters** (`[P]`, NOT lineage inputs): `BATCH_DATE`, `AS_OF_DATE`,
  `ENVIRONMENT`, `*_PATH`, `LOAD_MODE`, `BALANCE_FORMULA` (from `psets/*.pset`).
  `BATCH_DATE` binds the snapshot filter `:BATCH_DATE`; it selects rows, it is not
  a value source for `ACCRUED_INTEREST`.

## 6. Formula

```text
ACCRUED_INTEREST = round( ORIGINAL_PRINCIPAL
                          * ANNUAL_INTEREST_RATE
                          * ( days_between(ORIGINATION_DATE, SNAPSHOT_DATE) / 365.0 ),
                          2 )
```

Simple interest, 365-day basis, rounded to 2 decimals. `ANNUAL_INTEREST_RATE`
(`decimal(7.5)`) is treated as a fractional annual rate. No payment, write-off,
borrower, product, branch, or CDC input participates.

## 7. Findings (unresolved / ambiguous / inconsistent references)

| ID | Severity | Detail |
|---|---|---|
| record-format-label-mismatch | finding | `extract_loan_accounts` INPUT_TABLE declares `record_format=dml/loan_account_snapshot.dml`, but the REFORMAT declares `input_record_format=dml/loan_account.dml`. The XFR `in.*` fields match the source-shaped `dml/loan_account.dml`; treat that as the true input record. |
| date-format-mismatch | finding | `dml/loan_account.dml` uses `date("YYYY-MM-DD")` for `origination_date` and `date("\n")` for `snapshot_date`, while `dml/loan_account_snapshot.dml` uses `date(",")` for both. `ACCRUED_INTEREST` depends on `days_between(origination_date, snapshot_date)`, so the differing date labels are a static inconsistency. |
| cdc-side-branch | note | `cdc_loan_balances` output is not consumed by `compute_outstanding_balance` (reads the extract snapshot path). It contributes no hop; it appears only as a scheduling gate on `JOB_COMPUTE_OUTSTANDING_BALANCE`. |
| payments-not-in-accrued-interest | note | The `compute_outstanding_balance` JOIN attaches `payment_rollup`, but the accrued-interest expression uses only `acct.*`. `PAYMENT_TXN`/rollup fields are NOT inputs to `ACCRUED_INTEREST`. |
| dropped-dimensions | note | `extract_loan_accounts` SQL SELECTs BORROWER/LOAN_PRODUCT columns dropped by the XFR (re-sourced in `enrich_dimensions`). None feed `ACCRUED_INTEREST`. |
| rate-scale-assumption | note | `annual_interest_rate` (`decimal(7.5)`) is treated as a fractional annual rate; units confirmed only from the artifact arithmetic (no runtime data). |

All cited graph/XFR/DML/SQL/PSET/JIL paths were resolved on disk; no dangling
references were found for this attribute's chain.

## 8. Verification (GATE 1 — structural)

**Validator command (from repo root):**

```bash
python tools/validate_expected_lineage.py
# -> expected lineage answer key is structurally valid
```

**Answer-key applicability:** the checked-in answer key
`expected/outstanding_loan_balance_lineage.json` targets
`OUTSTANDING_LOAN_BALANCE`, **not** `ACCRUED_INTEREST`. Its top-level
`target`/`formula` and its full node/hop set therefore do **not** directly apply to
this attribute. Those checks are **skipped**; the answer key was **not** modified.

**Equivalent structural self-check performed (all pass):**

- Every hop resolves to a real graph/XFR reference on disk (7/7).
- Every hop is backed by a quoted `out.field :: expression;` (hops 1–4, 6, 7) or a
  quoted formula expression (hop 5).
- Every table edge resolves to a real `.mp` with matching links and DML.
- Every formula input traces back to a physical `LOAN_ACCOUNT` source column.
- No dangling nodes; no unresolved DML/SQL/PSET references in the chain.

**Agreement with the answer key (shared upstream):** the 4 source columns of
`ACCRUED_INTEREST` appear as answer-key nodes with matching
`graph=extract_loan_accounts`, `transform=xfr/extract_loan_accounts.xfr`, and
`stage_column` values; and the answer-key hop
`output=loan_balance_calc.accrued_interest` (graph `compute_outstanding_balance`,
transform `xfr/compute_outstanding_balance.xfr`) matches hop 5 here, formula
included. `ACCRUED_INTEREST` is a `+` summand of the answer key's
`OUTSTANDING_LOAN_BALANCE` formula, confirming the shared derivation node.

## 9. Cited artifacts

- Graphs: `graphs/extract_loan_accounts.mp`, `graphs/compute_outstanding_balance.mp`, `graphs/enrich_dimensions.mp`, `graphs/load_loan_portfolio_mart.mp` (+ off-path: `graphs/extract_payments.mp`, `graphs/rollup_payments.mp`, `graphs/cdc_loan_balances.mp`).
- Transforms: `xfr/extract_loan_accounts.xfr`, `xfr/compute_outstanding_balance.xfr`, `xfr/enrich_dimensions.xfr`, `xfr/load_loan_portfolio_mart.xfr`.
- DML: `dml/loan_account.dml`, `dml/loan_account_snapshot.dml`, `dml/loan_balance_calc.dml`, `dml/loan_portfolio_mart.dml`.
- SQL: `sql/oracle/extract_loan_accounts.sql`, `sql/oracle/loan_servicing_schema.sql`, `sql/teradata/reference_and_mart.sql`.
- PSETs: `psets/extract_loan_accounts.pset`, `psets/compute_outstanding_balance.pset`, `psets/enrich_dimensions.pset`, `psets/load_loan_portfolio_mart.pset`.
- Orchestration: `scheduler/loan_servicing.jil`, `scripts/run_extract_loan_accounts.ksh`, `scripts/setenv.ksh`.
- Answer key (reference only, not modified): `expected/outstanding_loan_balance_lineage.json`.
```
