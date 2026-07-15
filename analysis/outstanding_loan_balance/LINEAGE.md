# Static lineage: `TERADATA_DW.LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE`

## Scope and method

This is a static, file-only lineage analysis of the outstanding loan balance
attribute. It uses the checked-in graph exports, XFR transforms, DML layouts,
SQL, PSETs, shell wrappers, and JIL. No Ab Initio runtime, `air` command,
KornShell wrapper, or database connection was used. The machine-readable
result is [`LINEAGE.json`](LINEAGE.json).

The target is a Teradata reporting-mart metric calculated as:

```text
ORIGINAL_PRINCIPAL - CUMULATIVE_PRINCIPAL_PAID
+ ACCRUED_INTEREST - WRITTEN_OFF_AMOUNT
```

`ACCRUED_INTEREST` uses original principal, annual interest rate, the number
of days between origination and snapshot dates, a 365-day basis, and rounding
to two decimal places. The calculation is implemented in
[`xfr/compute_outstanding_balance.xfr`](../../xfr/compute_outstanding_balance.xfr).

## Source-to-target story

1. [`graphs/extract_loan_accounts.mp`](../../graphs/extract_loan_accounts.mp)
   extracts eligible `LOAN_ACCOUNT` rows as of `:BATCH_DATE`, with joins to
   `BORROWER` and `LOAN_PRODUCT`. Its
   [`xfr/extract_loan_accounts.xfr`](../../xfr/extract_loan_accounts.xfr)
   emits the account fields needed for the balance calculation into
   `loan_account_snapshot`; descriptive borrower/product fields selected by
   SQL are dropped by this XFR.
2. [`graphs/extract_payments.mp`](../../graphs/extract_payments.mp) selects
   posted `PAYMENT_TXN` rows through `:AS_OF_DATE`.
   [`xfr/extract_payments.xfr`](../../xfr/extract_payments.xfr) normalizes
   principal, payment date, and written-off amount into
   `payment_txn`.
3. [`graphs/rollup_payments.mp`](../../graphs/rollup_payments.mp) sorts by
   loan, payment date, and payment ID, then
   [`xfr/rollup_payments.xfr`](../../xfr/rollup_payments.xfr) aggregates
   principal and written-off amounts by `loan_id`.
4. [`graphs/compute_outstanding_balance.mp`](../../graphs/compute_outstanding_balance.mp)
   left-joins the account snapshot to the payment rollup on `loan_id`.
   The `acct` and `payments` references in
   [`xfr/compute_outstanding_balance.xfr`](../../xfr/compute_outstanding_balance.xfr)
   are resolved through the graph's JOIN links. The XFR derives accrued
   interest and then the outstanding balance in `loan_balance_calc`.
5. [`graphs/enrich_dimensions.mp`](../../graphs/enrich_dimensions.mp) carries
   the calculated balance through a join with borrower, product, and branch
   reference data. The balance is not recalculated by
   [`xfr/enrich_dimensions.xfr`](../../xfr/enrich_dimensions.xfr).
6. [`graphs/load_loan_portfolio_mart.mp`](../../graphs/load_loan_portfolio_mart.mp)
   and [`xfr/load_loan_portfolio_mart.xfr`](../../xfr/load_loan_portfolio_mart.xfr)
   map the enriched field to
   `TERADATA_DW.LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` using an
   `UPSERT` keyed by `LOAN_ID`.

The CDC graph is intentionally not in this attribute chain. Although
[`graphs/cdc_loan_balances.mp`](../../graphs/cdc_loan_balances.mp) appears in
orchestration, its output is not linked to the compute graph.

## Table-level dependency inventory

| Dependency | Role | Evidence |
|---|---|---|
| `ORACLE_LOAN_SERVICING.LOAN_ACCOUNT` | Original principal, interest rate, origination date, snapshot date, and loan keys | [`sql/oracle/loan_servicing_schema.sql`](../../sql/oracle/loan_servicing_schema.sql), [`sql/oracle/extract_loan_accounts.sql`](../../sql/oracle/extract_loan_accounts.sql), [`graphs/extract_loan_accounts.mp`](../../graphs/extract_loan_accounts.mp) |
| `ORACLE_LOAN_SERVICING.PAYMENT_TXN` | Principal payments, payment dates, and written-off amounts | [`sql/oracle/loan_servicing_schema.sql`](../../sql/oracle/loan_servicing_schema.sql), [`sql/oracle/extract_payments.sql`](../../sql/oracle/extract_payments.sql), [`graphs/extract_payments.mp`](../../graphs/extract_payments.mp) |
| `ORACLE_LOAN_SERVICING.BORROWER` | Reference enrichment; not a source of the balance formula | [`sql/oracle/extract_borrower.sql`](../../sql/oracle/extract_borrower.sql), [`graphs/enrich_dimensions.mp`](../../graphs/enrich_dimensions.mp) |
| `ORACLE_LOAN_SERVICING.LOAN_PRODUCT` | Account-extraction join; selected descriptive values are dropped before balance calculation | [`sql/oracle/extract_loan_accounts.sql`](../../sql/oracle/extract_loan_accounts.sql), [`xfr/extract_loan_accounts.xfr`](../../xfr/extract_loan_accounts.xfr) |
| `TERADATA_REFERENCE.PRODUCT_DIM` | Product enrichment | [`sql/teradata/reference_and_mart.sql`](../../sql/teradata/reference_and_mart.sql), [`sql/teradata/read_reference_dimensions.sql`](../../sql/teradata/read_reference_dimensions.sql), [`graphs/enrich_dimensions.mp`](../../graphs/enrich_dimensions.mp) |
| `TERADATA_REFERENCE.BRANCH_DIM` | Effective branch enrichment as of `:AS_OF_DATE` | [`sql/teradata/reference_and_mart.sql`](../../sql/teradata/reference_and_mart.sql), [`sql/teradata/read_reference_dimensions.sql`](../../sql/teradata/read_reference_dimensions.sql), [`graphs/enrich_dimensions.mp`](../../graphs/enrich_dimensions.mp) |
| `TERADATA_DW.LOAN_PORTFOLIO_MART` | Final target table | [`sql/teradata/reference_and_mart.sql`](../../sql/teradata/reference_and_mart.sql), [`graphs/load_loan_portfolio_mart.mp`](../../graphs/load_loan_portfolio_mart.mp) |

The intermediate record layouts are
[`dml/loan_account.dml`](../../dml/loan_account.dml),
[`dml/loan_account_snapshot.dml`](../../dml/loan_account_snapshot.dml),
[`dml/payment_txn.dml`](../../dml/payment_txn.dml),
[`dml/payment_rollup.dml`](../../dml/payment_rollup.dml),
[`dml/loan_balance_calc.dml`](../../dml/loan_balance_calc.dml), and
[`dml/loan_portfolio_mart.dml`](../../dml/loan_portfolio_mart.dml).

## Column-level mapping table

| # | From | To | Hop type | Exact XFR expression | Evidence |
|---:|---|---|---|---|---|
| 1 | `payment_txn.loan_id`, `payment_txn.principal_component`, `payment_txn.payment_date` | `payment_rollup.cumulative_principal_paid` | aggregation (rollup) | `out.cumulative_principal_paid + in.principal_component` (initialize: `in.principal_component`) | [`graphs/rollup_payments.mp`](../../graphs/rollup_payments.mp), [`xfr/rollup_payments.xfr`](../../xfr/rollup_payments.xfr), [`dml/payment_rollup.dml`](../../dml/payment_rollup.dml) |
| 2 | `payment_txn.loan_id`, `payment_txn.written_off_amount` | `payment_rollup.written_off_amount` | aggregation (rollup) | `out.written_off_amount + in.written_off_amount` (initialize: `in.written_off_amount`) | [`graphs/rollup_payments.mp`](../../graphs/rollup_payments.mp), [`xfr/rollup_payments.xfr`](../../xfr/rollup_payments.xfr), [`dml/payment_rollup.dml`](../../dml/payment_rollup.dml) |
| 3 | `loan_account_snapshot.original_principal`, `annual_interest_rate`, `origination_date`, `snapshot_date` | `loan_balance_calc.accrued_interest` | arithmetic derivation | `round( acct.original_principal * acct.annual_interest_rate * (days_between(acct.origination_date, acct.snapshot_date) / 365.0), 2)` | [`graphs/compute_outstanding_balance.mp`](../../graphs/compute_outstanding_balance.mp), [`xfr/compute_outstanding_balance.xfr`](../../xfr/compute_outstanding_balance.xfr), [`dml/loan_balance_calc.dml`](../../dml/loan_balance_calc.dml) |
| 4 | `loan_balance_calc.original_principal`, `cumulative_principal_paid`, `accrued_interest`, `written_off_amount` | `loan_balance_calc.outstanding_loan_balance` | arithmetic derivation | `round( out.original_principal - out.cumulative_principal_paid + out.accrued_interest - out.written_off_amount, 2)` | [`graphs/compute_outstanding_balance.mp`](../../graphs/compute_outstanding_balance.mp), [`xfr/compute_outstanding_balance.xfr`](../../xfr/compute_outstanding_balance.xfr), [`dml/loan_balance_calc.dml`](../../dml/loan_balance_calc.dml) |
| 5 | `loan_balance_calc.outstanding_loan_balance` | `loan_portfolio_mart.outstanding_loan_balance` | carry-forward | `balance.outstanding_loan_balance` | [`graphs/enrich_dimensions.mp`](../../graphs/enrich_dimensions.mp), [`xfr/enrich_dimensions.xfr`](../../xfr/enrich_dimensions.xfr), [`dml/loan_portfolio_mart.dml`](../../dml/loan_portfolio_mart.dml) |
| 6 | `loan_portfolio_mart.outstanding_loan_balance` | `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` | load (UPSERT) | `in.outstanding_loan_balance` | [`graphs/load_loan_portfolio_mart.mp`](../../graphs/load_loan_portfolio_mart.mp), [`xfr/load_loan_portfolio_mart.xfr`](../../xfr/load_loan_portfolio_mart.xfr), [`sql/teradata/reference_and_mart.sql`](../../sql/teradata/reference_and_mart.sql) |

The seven physical source-column nodes are:

* `LOAN_ACCOUNT.ORIGINAL_PRINCIPAL`
* `PAYMENT_TXN.PRINCIPAL_COMPONENT`
* `PAYMENT_TXN.PAYMENT_DATE`
* `PAYMENT_TXN.WRITTEN_OFF_AMOUNT`
* `LOAN_ACCOUNT.ANNUAL_INTEREST_RATE`
* `LOAN_ACCOUNT.ORIGINATION_DATE`
* `LOAN_ACCOUNT.SNAPSHOT_DATE`

Their extraction mappings are in
[`xfr/extract_loan_accounts.xfr`](../../xfr/extract_loan_accounts.xfr) and
[`xfr/extract_payments.xfr`](../../xfr/extract_payments.xfr).

## Mermaid flowchart

```mermaid
flowchart TD
  s1["[S] LOAN_ACCOUNT.ORIGINAL_PRINCIPAL"] --> a1["[I] loan_account_snapshot.original_principal"]
  s2["[S] PAYMENT_TXN.PRINCIPAL_COMPONENT"] --> p1["[I] payment_txn.principal_component"]
  s3["[S] PAYMENT_TXN.PAYMENT_DATE"] --> p2["[I] payment_txn.payment_date"]
  s4["[S] PAYMENT_TXN.WRITTEN_OFF_AMOUNT"] --> p3["[I] payment_txn.written_off_amount"]
  s5["[S] LOAN_ACCOUNT.ANNUAL_INTEREST_RATE"] --> a2["[I] loan_account_snapshot.annual_interest_rate"]
  s6["[S] LOAN_ACCOUNT.ORIGINATION_DATE"] --> a3["[I] loan_account_snapshot.origination_date"]
  s7["[S] LOAN_ACCOUNT.SNAPSHOT_DATE"] --> a4["[I] loan_account_snapshot.snapshot_date"]
  p1 --> r1["[I] payment_rollup.cumulative_principal_paid"]
  p2 --> r1
  p3 --> r2["[I] payment_rollup.written_off_amount"]
  a1 --> d1["[fx] loan_balance_calc.accrued_interest"]
  a2 --> d1
  a3 --> d1
  a4 --> d1
  a1 --> c1["[I] loan_balance_calc.original_principal"]
  r1 --> c2["[I] loan_balance_calc.cumulative_principal_paid"]
  r2 --> c3["[I] loan_balance_calc.written_off_amount"]
  c1 --> d2["[fx] loan_balance_calc.outstanding_loan_balance"]
  c2 --> d2
  d1 --> d2
  c3 --> d2
  d2 --> i1["[I] loan_portfolio_mart.outstanding_loan_balance"]
  i1 --> t1["[T] TERADATA_DW.LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE"]
```

Every lineage hop is represented. Source extraction is represented by the
source-node mappings; rollup, calculation, enrichment, and load hops remain
separate and are not collapsed into source-to-target shortcuts.

### Field-kind legend

| Tag | Field kind | Meaning |
|---|---|---|
| `[S]` | Source column | Physical source-table column in Oracle |
| `[I]` | Intermediate field | A field in an Ab Initio staging or intermediate DML |
| `[fx]` | Derived field | A calculated XFR output |
| `[T]` | Target column | Final Teradata mart column |
| `[P]` | Runtime parameter | PSET, graph, shell, or SQL bind metadata; excluded from the column graph |

## Runtime parameters

Runtime metadata is kept separate from source columns. Relevant parameters
are `BATCH_DATE`, `AS_OF_DATE`, staging paths, `ORACLE_CONNECTION`,
`TERADATA_REFERENCE_CONNECTION`, `TERADATA_CONNECTION`, `TARGET_TABLE`,
`LOAD_MODE`, `KEY_COLUMN`, and the compute `BALANCE_FORMULA`. Evidence is in
[`psets/extract_loan_accounts.pset`](../../psets/extract_loan_accounts.pset),
[`psets/extract_payments.pset`](../../psets/extract_payments.pset),
[`psets/cdc_loan_balances.pset`](../../psets/cdc_loan_balances.pset),
[`psets/rollup_payments.pset`](../../psets/rollup_payments.pset),
[`psets/compute_outstanding_balance.pset`](../../psets/compute_outstanding_balance.pset),
[`psets/enrich_dimensions.pset`](../../psets/enrich_dimensions.pset), and
[`psets/load_loan_portfolio_mart.pset`](../../psets/load_loan_portfolio_mart.pset).
SQL binds are `:BATCH_DATE` in
[`sql/oracle/extract_loan_accounts.sql`](../../sql/oracle/extract_loan_accounts.sql)
and `:AS_OF_DATE` in
[`sql/oracle/extract_payments.sql`](../../sql/oracle/extract_payments.sql) and
[`sql/teradata/read_reference_dimensions.sql`](../../sql/teradata/read_reference_dimensions.sql).

## Orchestration

The wrapper order in
[`scripts/run_loan_balance_flow.ksh`](../../scripts/run_loan_balance_flow.ksh)
is:

```text
extract loan accounts
extract payments
CDC loan balances
roll up payments
compute outstanding balance
enrich dimensions
load loan portfolio mart
```

The independent extraction wrappers are
[`scripts/run_extract_loan_accounts.ksh`](../../scripts/run_extract_loan_accounts.ksh)
and [`scripts/run_extract_payments.ksh`](../../scripts/run_extract_payments.ksh);
shared environment metadata is in
[`scripts/setenv.ksh`](../../scripts/setenv.ksh). The JIL dependency chain in
[`scheduler/loan_servicing.jil`](../../scheduler/loan_servicing.jil) gates
compute on both CDC and rollup, then gates enrichment and load sequentially.
This is an orchestration dependency, not a data-lineage edge: CDC output is
not linked into compute.

## SQL reconciliation

* Embedded account extraction SQL in
  [`graphs/extract_loan_accounts.mp`](../../graphs/extract_loan_accounts.mp)
  is equivalent to
  [`sql/oracle/extract_loan_accounts.sql`](../../sql/oracle/extract_loan_accounts.sql)
  for selected columns, joins, filters, and `:BATCH_DATE`.
* Embedded payment SQL in
  [`graphs/extract_payments.mp`](../../graphs/extract_payments.mp) is
  equivalent to
  [`sql/oracle/extract_payments.sql`](../../sql/oracle/extract_payments.sql)
  for selected columns, filters, and `:AS_OF_DATE`.
* The borrower block in
  [`graphs/enrich_dimensions.mp`](../../graphs/enrich_dimensions.mp) matches
  [`sql/oracle/extract_borrower.sql`](../../sql/oracle/extract_borrower.sql).
  Its product and branch blocks match the corresponding statements in
  [`sql/teradata/read_reference_dimensions.sql`](../../sql/teradata/read_reference_dimensions.sql).
* The embedded load `INSERT` has no `sql_file`; it was reconciled against
  [`sql/teradata/reference_and_mart.sql`](../../sql/teradata/reference_and_mart.sql)
  and [`xfr/load_loan_portfolio_mart.xfr`](../../xfr/load_loan_portfolio_mart.xfr).
* No SQL is embedded in the CDC, rollup, or compute graphs. The notable
  reconciliation findings are the account record-format label mismatch, the
  dropped account-extraction dimension fields, and the CDC `as_of_date`
  reference absent from the snapshot DML.

## Findings and unresolved references

| ID | Finding | Impact / disposition | Evidence |
|---|---|---|---|
| F1 | `cdc_loan_balances` is a side branch and is not consumed by compute. | Do not wire CDC status into the balance chain. | [`graphs/cdc_loan_balances.mp`](../../graphs/cdc_loan_balances.mp), [`graphs/compute_outstanding_balance.mp`](../../graphs/compute_outstanding_balance.mp), [`scheduler/loan_servicing.jil`](../../scheduler/loan_servicing.jil) |
| F2 | CDC XFR references `new.as_of_date`, absent from `dml/loan_account_snapshot.dml` (which has `snapshot_date`). | Unresolved metadata/schema reference; CDC lineage is excluded from the target chain. | [`xfr/cdc_loan_balances.xfr`](../../xfr/cdc_loan_balances.xfr), [`dml/loan_account_snapshot.dml`](../../dml/loan_account_snapshot.dml) |
| F3 | Account INPUT_TABLE says `loan_account_snapshot.dml`, while the REFORMAT input says `loan_account.dml`. | XFR `in.*` fields match `loan_account.dml`; report the label inconsistency rather than silently correcting the graph. | [`graphs/extract_loan_accounts.mp`](../../graphs/extract_loan_accounts.mp), [`xfr/extract_loan_accounts.xfr`](../../xfr/extract_loan_accounts.xfr), [`dml/loan_account.dml`](../../dml/loan_account.dml) |
| F4 | Account extraction SQL selects borrower/product descriptive columns that the XFR drops. | No edges were created for dropped fields; dimensions are re-sourced in enrichment. | [`sql/oracle/extract_loan_accounts.sql`](../../sql/oracle/extract_loan_accounts.sql), [`xfr/extract_loan_accounts.xfr`](../../xfr/extract_loan_accounts.xfr), [`xfr/enrich_dimensions.xfr`](../../xfr/enrich_dimensions.xfr) |
| F5 | `acct.*` and `payments.*` are JOIN aliases. | Resolved through `join_account_payments` links: account snapshot is `acct`, payment rollup is `payments`. | [`graphs/compute_outstanding_balance.mp`](../../graphs/compute_outstanding_balance.mp), [`xfr/compute_outstanding_balance.xfr`](../../xfr/compute_outstanding_balance.xfr) |
| F6 | No live runtime or database was used. | Runtime values, row counts, and actual database behavior remain unverified. | Static-analysis scope in [`README.md`](../../README.md) |

## GATE 1 validation

The required command was run from the repository root:

```text
python tools/validate_expected_lineage.py
```

Result:

```text
expected lineage answer key is structurally valid
```

The generated chain reproduces all **7 of 7 source nodes** and all **6 of 6
hops** from
[`expected/outstanding_loan_balance_lineage.json`](../../expected/outstanding_loan_balance_lineage.json),
with matching `graph`, `transform`, and `stage_column` values for every source
node and matching graph, transform, and output/stage values for every hop.
The answer key's hop records use `output`/`inputs`; this deliverable uses the
required richer `from`/`to` representation while retaining the same hop
identity and exact XFR expressions. No discrepancies were found in the
answer-key chain comparison.

The answer key itself was not modified.
