# Lineage — `LOAN_PORTFOLIO_MART.CUMULATIVE_PRINCIPAL_PAID`

**Target attribute:** `TERADATA_DW.LOAN_PORTFOLIO_MART.CUMULATIVE_PRINCIPAL_PAID`
**Analysis type:** static, file-based (no Ab Initio runtime, no live Oracle/Teradata)
**Repository:** `Persistent-Systems-Test/ts-abinitio-loan-servicing`
**Derivation type:** aggregation (rollup `SUM`) followed by carry-forward
**Column-level hop count:** 5

## Source-to-target story

`CUMULATIVE_PRINCIPAL_PAID` is the running total of the **principal portion of
posted loan payments** for each loan account, as of the batch `AS_OF_DATE`.

The value originates from a single source column,
`ORACLE_LOAN_SERVICING.PAYMENT_TXN.PRINCIPAL_COMPONENT`:

1. `extract_payments` selects posted payments from Oracle and normalizes them
   to a staging file (`payment_txn.principal_component`).
2. `rollup_payments` sums `principal_component` per `loan_id`, producing
   `payment_rollup.cumulative_principal_paid` — this is where the aggregation
   happens.
3. `compute_outstanding_balance` joins the payment rollup to the account
   snapshot (on `loan_id`) and carries the summed value forward unchanged into
   `loan_balance_calc.cumulative_principal_paid` (it is also consumed as a term
   of the separate `outstanding_loan_balance` formula, but that is a different
   attribute).
4. `enrich_dimensions` joins the balance record to borrower/product/branch
   dimensions and carries the value forward into the mart-shaped record.
5. `load_loan_portfolio_mart` UPSERTs the record into Teradata, mapping to
   `LOAN_PORTFOLIO_MART.CUMULATIVE_PRINCIPAL_PAID`.

Unlike `OUTSTANDING_LOAN_BALANCE`, this attribute involves **no arithmetic
formula at the mart** — only a rollup sum upstream plus pass-through carries.

## Formula / aggregation rule

```text
CUMULATIVE_PRINCIPAL_PAID =
  SUM(PAYMENT_TXN.PRINCIPAL_COMPONENT)
  GROUP BY LOAN_ID
  WHERE PAYMENT_STATUS = 'POSTED' AND PAYMENT_DATE <= :AS_OF_DATE
```

Implemented as a ROLLUP init/accumulate in `xfr/rollup_payments.xfr`:

```text
/* initialize */  out.cumulative_principal_paid :: in.principal_component;
/* accumulate */  out.cumulative_principal_paid :: out.cumulative_principal_paid + in.principal_component;
```

## Table-level dependency inventory

| Stage (graph) | Graph file | Input | Output | Kind |
|---|---|---|---|---|
| `extract_payments` | `graphs/extract_payments.mp` | `ORACLE_LOAN_SERVICING.PAYMENT_TXN` (INPUT_TABLE) | `$PAYMENT_STAGING_PATH` file (`dml/payment_txn.dml`) | extract + REFORMAT |
| `rollup_payments` | `graphs/rollup_payments.mp` | staging `dml/payment_txn.dml` | `$PAYMENT_ROLLUP_PATH` file (`dml/payment_rollup.dml`) | SORT + ROLLUP (key `loan_id`) |
| `compute_outstanding_balance` | `graphs/compute_outstanding_balance.mp` | `dml/loan_account_snapshot.dml` (left) + `dml/payment_rollup.dml` (right) | `$BALANCE_CALC_PATH` file (`dml/loan_balance_calc.dml`) | JOIN `loan_id` (left_outer) + REFORMAT |
| `enrich_dimensions` | `graphs/enrich_dimensions.mp` | `dml/loan_balance_calc.dml` + borrower/product/branch | `$ENRICHED_LOAN_PATH` file (`dml/loan_portfolio_mart.dml`) | JOIN |
| `load_loan_portfolio_mart` | `graphs/load_loan_portfolio_mart.mp` | enriched file (`dml/loan_portfolio_mart.dml`) | `TERADATA_DW.LOAN_PORTFOLIO_MART` (OUTPUT_TABLE) | UPSERT (key `LOAN_ID`) |

## Column-level mapping table

| # | From | To | Graph | Transform (XFR) | Hop type | Expression / rule |
|---|---|---|---|---|---|---|
| 1 | `PAYMENT_TXN.PRINCIPAL_COMPONENT` **[S]** | `payment_txn.principal_component` **[I]** | `extract_payments` | `xfr/extract_payments.xfr` | direct map | `out.principal_component :: in.principal_component;` |
| 2 | `payment_txn.principal_component` **[I]** | `payment_rollup.cumulative_principal_paid` **[fx]** | `rollup_payments` | `xfr/rollup_payments.xfr` | aggregation (rollup) | init `:: in.principal_component;` / accum `:: out.cumulative_principal_paid + in.principal_component;` (group by `loan_id`) |
| 3 | `payment_rollup.cumulative_principal_paid` **[fx]** | `loan_balance_calc.cumulative_principal_paid` **[I]** | `compute_outstanding_balance` | `xfr/compute_outstanding_balance.xfr` | carry-forward | `out.cumulative_principal_paid :: payments.cumulative_principal_paid;` (`payments` = right JOIN port) |
| 4 | `loan_balance_calc.cumulative_principal_paid` **[I]** | `loan_portfolio_mart.cumulative_principal_paid` **[I]** | `enrich_dimensions` | `xfr/enrich_dimensions.xfr` | carry-forward | `out.cumulative_principal_paid :: balance.cumulative_principal_paid;` (`balance` = `balance_input.out`) |
| 5 | `loan_portfolio_mart.cumulative_principal_paid` **[I]** | `LOAN_PORTFOLIO_MART.CUMULATIVE_PRINCIPAL_PAID` **[T]** | `load_loan_portfolio_mart` | `xfr/load_loan_portfolio_mart.xfr` | load (UPSERT) | `out.cumulative_principal_paid :: in.cumulative_principal_paid;` UPSERT key `LOAN_ID` |

**Field-kind legend:** **[S]** source column · **[I]** intermediate/carry-forward
field · **[fx]** derived (aggregated) field · **[T]** target mart column ·
**[P]** runtime parameter.

Grouping/join key `PAYMENT_TXN.LOAN_ID` **[S]** flows in parallel as the ROLLUP
group key and the downstream JOIN key; it does not contribute a value to the
sum.

## Runtime parameters (metadata — **not** source-column lineage) **[P]**

| Parameter | Where | Role |
|---|---|---|
| `AS_OF_DATE` | `psets/extract_payments.pset`, `psets/rollup_payments.pset`, others | Batch as-of date; bound as `:AS_OF_DATE` in the extraction filter |
| `ENVIRONMENT` | `psets/*.pset` | Runtime environment selector |
| `ORACLE_CONNECTION` | `psets/extract_payments.pset` | Oracle connection (`ORACLE_LOAN_SERVICING`) |
| `PAYMENT_STAGING_PATH` | `psets/extract_payments.pset`, `psets/rollup_payments.pset` | Normalized-payment staging file path |
| `PAYMENT_ROLLUP_PATH` | `psets/rollup_payments.pset` | Rollup output file path |
| `BALANCE_CALC_PATH` | `psets/compute_outstanding_balance.pset` | Balance-calc file path |
| `ENRICHED_LOAN_PATH` | `psets/enrich_dimensions.pset` / `load_loan_portfolio_mart.pset` | Enriched mart-shaped file path |
| `KEY_COLUMN` | `psets/rollup_payments.pset` | Documented rollup key (`loan_id`) |

## Orchestration

Execution order (from `scheduler/loan_servicing.jil`, `scripts/*.ksh`):

```text
extract_payments -> rollup_payments -> compute_outstanding_balance
  -> enrich_dimensions -> load_loan_portfolio_mart
```

## Dataflow diagram

```mermaid
flowchart TD
  S1["PAYMENT_TXN.PRINCIPAL_COMPONENT [S] (Oracle)"]
  I1["payment_txn.principal_component [I] (staging)"]
  F1["payment_rollup.cumulative_principal_paid [fx] (rollup SUM by loan_id)"]
  I2["loan_balance_calc.cumulative_principal_paid [I]"]
  I3["loan_portfolio_mart.cumulative_principal_paid [I] (enriched file)"]
  T1["LOAN_PORTFOLIO_MART.CUMULATIVE_PRINCIPAL_PAID [T] (Teradata)"]

  S1 -->|"extract_payments / extract_payments.xfr: direct map"| I1
  I1 -->|"rollup_payments / rollup_payments.xfr: aggregation (SUM by loan_id)"| F1
  F1 -->|"compute_outstanding_balance / compute_outstanding_balance.xfr: carry-forward (payments alias)"| I2
  I2 -->|"enrich_dimensions / enrich_dimensions.xfr: carry-forward (balance alias)"| I3
  I3 -->|"load_loan_portfolio_mart / load_loan_portfolio_mart.xfr: load UPSERT (key LOAN_ID)"| T1
```

## Cited artifacts (all resolve on disk)

- Graphs: `graphs/extract_payments.mp`, `graphs/rollup_payments.mp`, `graphs/compute_outstanding_balance.mp`, `graphs/enrich_dimensions.mp`, `graphs/load_loan_portfolio_mart.mp`
- XFRs: `xfr/extract_payments.xfr`, `xfr/rollup_payments.xfr`, `xfr/compute_outstanding_balance.xfr`, `xfr/enrich_dimensions.xfr`, `xfr/load_loan_portfolio_mart.xfr`
- DMLs: `dml/payment_txn.dml`, `dml/payment_rollup.dml`, `dml/loan_balance_calc.dml`, `dml/loan_portfolio_mart.dml`, `dml/loan_account_snapshot.dml`
- SQL: `sql/oracle/extract_payments.sql`, `sql/teradata/reference_and_mart.sql`
- PSETs: `psets/extract_payments.pset`, `psets/rollup_payments.pset`, `psets/compute_outstanding_balance.pset`, `psets/enrich_dimensions.pset`, `psets/load_loan_portfolio_mart.pset`
- Orchestration: `scheduler/loan_servicing.jil`, `scripts/run_extract_payments.ksh`, `scripts/run_loan_balance_flow.ksh`, `scripts/setenv.ksh`

## Findings — unresolved / ambiguous / out-of-path references

| Finding | Type | Detail |
|---|---|---|
| Reused DML in `extract_payments` | record_format reuse | `dml/payment_txn.dml` labels the INPUT_TABLE, both REFORMAT ports, and the staging file. Field sets match, so lineage is unaffected. |
| Positional JOIN alias binding | ambiguity (resolved) | `compute_outstanding_balance.xfr` uses aliases `acct`/`payments`, but the JOIN declares only `left`/`right` ports with no named aliases. Resolved positionally (left=`acct`, right=`payments`). |
| CDC is an unconsumed side branch | out of path | `graphs/cdc_loan_balances.mp` (`COMPARE_RECORDS_BY_KEY` on `loan_id`) is not consumed by the balance chain and does not participate in this attribute's lineage. |
| Sibling rollup outputs | informational | `rollup_payments` also emits `cumulative_interest_paid`, `written_off_amount`, `payment_as_of_date`; these are separate chains, not part of `CUMULATIVE_PRINCIPAL_PAID`. |
| SQL reconciliation | consistent | Embedded SQL in `extract_payments.mp` matches `sql/oracle/extract_payments.sql` (same columns and `WHERE PAYMENT_DATE <= :AS_OF_DATE AND PAYMENT_STATUS = 'POSTED'`). |

## Verification (GATE 1)

- `python tools/validate_expected_lineage.py` → `expected lineage answer key is structurally valid` (exit 0).
- The answer key `expected/outstanding_loan_balance_lineage.json` targets
  `OUTSTANDING_LOAN_BALANCE`; its full node/hop set (7 source nodes, accrued
  interest, arithmetic balance formula, etc.) **does not directly apply** to
  `CUMULATIVE_PRINCIPAL_PAID`. Those attribute-specific checks are therefore
  **skipped by design**.
- **Structural self-check performed instead:** every cited graph/XFR/DML/SQL/PSET
  path was confirmed to exist on disk, and each of the 5 hops is backed by a
  quoted XFR expression (or the load INSERT statement) plus a resolved
  `link`/port binding. No dangling nodes; the single value-bearing source column
  (`PAYMENT_TXN.PRINCIPAL_COMPONENT`) traces to a physical Oracle column.
- **Agreement with the answer key:** hops 1–2 here
  (`PAYMENT_TXN.PRINCIPAL_COMPONENT` → `payment_txn.principal_component` →
  `payment_rollup.cumulative_principal_paid`) reproduce the answer key's
  principal-component source node and rollup hop with matching
  `graph`/`transform`/`stage_column`. The answer key was **not** modified.
