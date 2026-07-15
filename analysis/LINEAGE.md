# Column lineage: `TERADATA_DW.LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE`

## Scope and method

This is a static, read-only analysis of the checked-in graph exports, XFR
assignments, DML layouts, embedded SQL, companion SQL, PSET metadata, and
orchestration files. No Oracle, Teradata, Ab Initio, `air`, shell wrapper, or
scheduler runtime was used. Runtime PSET values are metadata and are kept
outside the column graph.

The target is a **column-level** lineage result. Table-level dependencies are
reported separately below; a table dependency does not imply that every column
in that table contributes to this target.

## Target and formula

The target is defined in `sql/teradata/reference_and_mart.sql` and
`dml/loan_portfolio_mart.dml`, then loaded by
`graphs/load_loan_portfolio_mart.mp` through
`xfr/load_loan_portfolio_mart.xfr`:

```text
TERADATA_DW.LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE
```

The balance derivation is in `xfr/compute_outstanding_balance.xfr`. The exact
XFR expressions are:

```text
out.accrued_interest :: round(
    acct.original_principal
    * acct.annual_interest_rate
    * (days_between(acct.origination_date, acct.snapshot_date) / 365.0), 2);
```

```text
out.outstanding_loan_balance :: round(
    out.original_principal
    - out.cumulative_principal_paid
    + out.accrued_interest
    - out.written_off_amount, 2);
```

Thus, in business terms:

```text
ORIGINAL_PRINCIPAL
- CUMULATIVE_PRINCIPAL_PAID
+ ACCRUED_INTEREST
- WRITTEN_OFF_AMOUNT
```

Accrued interest uses the day count between origination and snapshot dates and
a 365-day basis.

## Table-level lineage

| From table/record | To table/record | Evidence | Role |
|---|---|---|---|
| `ORACLE_LOAN_SERVICING.LOAN_ACCOUNT` | `loan_account_snapshot` | `graphs/extract_loan_accounts.mp`, `sql/oracle/extract_loan_accounts.sql`, `xfr/extract_loan_accounts.xfr` | Account source extraction and snapshot normalization |
| `ORACLE_LOAN_SERVICING.PAYMENT_TXN` | `payment_txn` | `graphs/extract_payments.mp`, `sql/oracle/extract_payments.sql`, `xfr/extract_payments.xfr` | Posted-payment extraction and normalization |
| `payment_txn` | `payment_rollup` | `graphs/rollup_payments.mp`, `xfr/rollup_payments.xfr` | Sort and rollup by `loan_id` |
| `loan_account_snapshot` + `payment_rollup` | `loan_balance_calc` | `graphs/compute_outstanding_balance.mp`, `xfr/compute_outstanding_balance.xfr` | Left outer join by `loan_id` and balance derivation |
| `loan_balance_calc` | `loan_portfolio_mart` record | `graphs/enrich_dimensions.mp`, `xfr/enrich_dimensions.xfr` | Balance carry-forward through dimension-enrichment join |
| `loan_portfolio_mart` record | `TERADATA_DW.LOAN_PORTFOLIO_MART` | `graphs/load_loan_portfolio_mart.mp`, `xfr/load_loan_portfolio_mart.xfr`, `sql/teradata/reference_and_mart.sql` | `UPSERT` keyed by `LOAN_ID` |

`BORROWER`, `PRODUCT_DIM`, and `BRANCH_DIM` are table-level inputs to the
enrichment graph, but none contributes to this target column. Their fields
are not used by the `outstanding_loan_balance` assignment.

## Complete column-level chain

### Account extraction hop

`sql/oracle/extract_loan_accounts.sql` and the embedded SQL in
`graphs/extract_loan_accounts.mp` select the account columns, including
`ORIGINAL_PRINCIPAL`, `ANNUAL_INTEREST_RATE`, `ORIGINATION_DATE`, and
`SNAPSHOT_DATE`, from `LOAN_ACCOUNT`. The account query joins `BORROWER` and
`LOAN_PRODUCT`, filters `la.SNAPSHOT_DATE = :BATCH_DATE`, and keeps
`OPEN`/`DELINQUENT` accounts.

`xfr/extract_loan_accounts.xfr` maps each source field through the
`reformat_account_snapshot` component:

| Source column | Intermediate field | Rule |
|---|---|---|
| `LOAN_ACCOUNT.ORIGINAL_PRINCIPAL` | `loan_account_snapshot.original_principal` | `out.original_principal :: in.original_principal;` |
| `LOAN_ACCOUNT.ANNUAL_INTEREST_RATE` | `loan_account_snapshot.annual_interest_rate` | `out.annual_interest_rate :: in.annual_interest_rate;` |
| `LOAN_ACCOUNT.ORIGINATION_DATE` | `loan_account_snapshot.origination_date` | `out.origination_date :: in.origination_date;` |
| `LOAN_ACCOUNT.SNAPSHOT_DATE` | `loan_account_snapshot.snapshot_date` | `out.snapshot_date :: in.snapshot_date;` |

The graph link is:

```text
link oracle_input_loan_accounts.out -> reformat_account_snapshot.in;
```

### Payment extraction hops

`sql/oracle/extract_payments.sql` and the embedded SQL in
`graphs/extract_payments.mp` select `PAYMENT_DATE`,
`PRINCIPAL_COMPONENT`, and `WRITTEN_OFF_AMOUNT` from `PAYMENT_TXN`, filtering
to `PAYMENT_DATE <= :AS_OF_DATE` and `PAYMENT_STATUS = 'POSTED'`.

`xfr/extract_payments.xfr` maps:

| Source column | Intermediate field | Rule |
|---|---|---|
| `PAYMENT_TXN.PRINCIPAL_COMPONENT` | `payment_txn.principal_component` | `out.principal_component :: in.principal_component;` |
| `PAYMENT_TXN.PAYMENT_DATE` | `payment_txn.payment_date` | `out.payment_date :: in.payment_date;` |
| `PAYMENT_TXN.WRITTEN_OFF_AMOUNT` | `payment_txn.written_off_amount` | `out.written_off_amount :: if (in.payment_status == "POSTED") in.written_off_amount else 0;` |

The graph links are:

```text
link oracle_input_payment_txn.out -> normalize_posted_payments.in;
link normalize_posted_payments.out -> payment_staging_output.in;
```

### Payment rollup hops

`graphs/rollup_payments.mp` reads `dml/payment_txn.dml`, sorts by
`loan_id, payment_date, payment_id`, and rolls up by `loan_id` using
`xfr/rollup_payments.xfr`.

The complete payment intermediate chain is:

| Input field | Output field | Rollup rule |
|---|---|---|
| `payment_txn.principal_component` | `payment_rollup.cumulative_principal_paid` | Initialize with `in.principal_component`; accumulate with `out.cumulative_principal_paid + in.principal_component` |
| `payment_txn.payment_date` | `payment_rollup.payment_as_of_date` | Initialize with `in.payment_date`; accumulate with `max(out.payment_as_of_date, in.payment_date)` |
| `payment_txn.written_off_amount` | `payment_rollup.written_off_amount` | Initialize with `in.written_off_amount`; accumulate with `out.written_off_amount + in.written_off_amount` |

The graph links are:

```text
link payment_input.out -> sort_by_loan.in;
link sort_by_loan.out -> payment_rollup.in;
link payment_rollup.out -> rollup_output.in;
```

`PAYMENT_DATE` is included as a source node because it participates in sort
order and produces `payment_rollup.payment_as_of_date`; it is not a direct
term in the final balance arithmetic.

### Account/payment join and balance calculation

`graphs/compute_outstanding_balance.mp` reads
`loan_account_snapshot.dml` and `payment_rollup.dml`, then performs a
left-outer `JOIN` on `loan_id`:

```text
left = account_snapshot_input.out;
right = payment_rollup_input.out;
join_type = "left_outer";
```

The graph link into the balance transform is:

```text
link join_account_payments.out -> balance_reformat.in;
```

In `xfr/compute_outstanding_balance.xfr`, `acct.*` resolves to the left
`account_snapshot_input.out` port and `payments.*` resolves to the right
`payment_rollup_input.out` port. The relevant carry-forward assignments are:

```text
out.original_principal :: acct.original_principal;
out.cumulative_principal_paid :: payments.cumulative_principal_paid;
out.written_off_amount :: payments.written_off_amount;
```

These produce:

| Joined input | `loan_balance_calc` field | Hop type |
|---|---|---|
| `acct.original_principal` = `loan_account_snapshot.original_principal` | `loan_balance_calc.original_principal` | carry-forward |
| `payments.cumulative_principal_paid` = `payment_rollup.cumulative_principal_paid` | `loan_balance_calc.cumulative_principal_paid` | carry-forward |
| `payments.written_off_amount` = `payment_rollup.written_off_amount` | `loan_balance_calc.written_off_amount` | carry-forward |
| `acct.original_principal`, `acct.annual_interest_rate`, `acct.origination_date`, `acct.snapshot_date` | `loan_balance_calc.accrued_interest` | arithmetic derivation |

The accrued-interest calculation is therefore explicitly:

```text
loan_account_snapshot.original_principal
* loan_account_snapshot.annual_interest_rate
* (days_between(
    loan_account_snapshot.origination_date,
    loan_account_snapshot.snapshot_date
  ) / 365.0)
```

rounded to two decimal places. The final balance is then calculated from the
four `loan_balance_calc` fields:

```text
loan_balance_calc.original_principal
- loan_balance_calc.cumulative_principal_paid
+ loan_balance_calc.accrued_interest
- loan_balance_calc.written_off_amount
```

rounded to two decimal places. The second graph link is:

```text
link balance_reformat.out -> balance_output.in;
```

### Enrichment and mart-load hops

`xfr/enrich_dimensions.xfr` carries the calculated field from the balance
record through the balance port of the enrichment join:

```text
out.outstanding_loan_balance :: balance.outstanding_loan_balance;
```

The graph link is:

```text
link balance_input.out -> enrich_join.balance;
```

This produces the intermediate
`loan_portfolio_mart.outstanding_loan_balance`.

Finally, `xfr/load_loan_portfolio_mart.xfr` maps:

```text
out.outstanding_loan_balance :: in.outstanding_loan_balance;
```

through `mart_output`, whose embedded SQL inserts the value into the
`OUTSTANDING_LOAN_BALANCE` target column. The final graph link is:

```text
link enriched_input.out -> mart_output.in;
```

This is a distinct `load (UPSERT)` hop, not a shortcut from the calculation
directly to the physical mart.

## Mermaid dataflow

```mermaid
flowchart TD
  s_op["[S] LOAN_ACCOUNT.ORIGINAL_PRINCIPAL"]
  s_rate["[S] LOAN_ACCOUNT.ANNUAL_INTEREST_RATE"]
  s_orig["[S] LOAN_ACCOUNT.ORIGINATION_DATE"]
  s_snap["[S] LOAN_ACCOUNT.SNAPSHOT_DATE"]
  s_pc["[S] PAYMENT_TXN.PRINCIPAL_COMPONENT"]
  s_pd["[S] PAYMENT_TXN.PAYMENT_DATE"]
  s_wo["[S] PAYMENT_TXN.WRITTEN_OFF_AMOUNT"]

  a_op["[I] loan_account_snapshot.original_principal"]
  a_rate["[I] loan_account_snapshot.annual_interest_rate"]
  a_orig["[I] loan_account_snapshot.origination_date"]
  a_snap["[I] loan_account_snapshot.snapshot_date"]
  p_pc["[I] payment_txn.principal_component"]
  p_pd["[I] payment_txn.payment_date"]
  p_wo["[I] payment_txn.written_off_amount"]

  r_pc["[I] payment_rollup.cumulative_principal_paid"]
  r_pd["[I] payment_rollup.payment_as_of_date"]
  r_wo["[I] payment_rollup.written_off_amount"]

  b_op["[I] loan_balance_calc.original_principal"]
  b_pc["[I] loan_balance_calc.cumulative_principal_paid"]
  b_wo["[I] loan_balance_calc.written_off_amount"]
  b_ai["[fx] loan_balance_calc.accrued_interest"]
  b_ob["[fx] loan_balance_calc.outstanding_loan_balance"]
  e_ob["[I] loan_portfolio_mart.outstanding_loan_balance"]
  t_ob["[T] TERADATA_DW.LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE"]

  s_op -->|"extract_loan_accounts / extract_loan_accounts.xfr"| a_op
  s_rate -->|"extract_loan_accounts / extract_loan_accounts.xfr"| a_rate
  s_orig -->|"extract_loan_accounts / extract_loan_accounts.xfr"| a_orig
  s_snap -->|"extract_loan_accounts / extract_loan_accounts.xfr"| a_snap
  s_pc -->|"extract_payments / extract_payments.xfr"| p_pc
  s_pd -->|"extract_payments / extract_payments.xfr"| p_pd
  s_wo -->|"extract_payments / extract_payments.xfr conditional map"| p_wo

  p_pc -->|"rollup_payments / rollup_payments.xfr init + accumulate"| r_pc
  p_pd -->|"rollup_payments / rollup_payments.xfr max by loan"| r_pd
  p_wo -->|"rollup_payments / rollup_payments.xfr init + accumulate"| r_wo

  a_op -->|"compute_outstanding_balance / acct alias carry"| b_op
  r_pc -->|"compute_outstanding_balance / payments alias carry"| b_pc
  r_wo -->|"compute_outstanding_balance / payments alias carry"| b_wo
  a_op -->|"365-day arithmetic"| b_ai
  a_rate -->|"365-day arithmetic"| b_ai
  a_orig -->|"365-day day count"| b_ai
  a_snap -->|"365-day day count"| b_ai
  b_op -->|"balance formula"| b_ob
  b_pc -->|"balance formula"| b_ob
  b_ai -->|"balance formula"| b_ob
  b_wo -->|"balance formula"| b_ob
  b_ob -->|"enrich_dimensions / balance alias carry"| e_ob
  e_ob -->|"load_loan_portfolio_mart / UPSERT"| t_ob
```

## DML evidence

Relevant layouts and fields:

- `dml/loan_account.dml`: `original_principal` (`decimal("15.2")`),
  `annual_interest_rate` (`decimal("7.5")`), `origination_date`
  (`date("YYYY-MM-DD")`), and `snapshot_date` (`date("\n")`).
- `dml/loan_account_snapshot.dml`: the same account fields, with
  `origination_date` and `snapshot_date` comma-delimited, plus payment totals
  and `balance_status`.
- `dml/payment_txn.dml`: `payment_date` (`date(",")`),
  `principal_component` and `written_off_amount` (`decimal("15.2")`).
- `dml/payment_rollup.dml`: `cumulative_principal_paid`,
  `written_off_amount`, and `payment_as_of_date`.
- `dml/loan_balance_calc.dml`: `original_principal`,
  `cumulative_principal_paid`, `accrued_interest`,
  `written_off_amount`, and `outstanding_loan_balance`.
- `dml/loan_portfolio_mart.dml`: final mart-shaped
  `outstanding_loan_balance` field (`decimal("15.2")`).

## Runtime parameters and orchestration

`PSET_FILE`, `BATCH_DATE`, `AS_OF_DATE`, staging paths, and database
connection names control execution metadata. They are not source columns and
are not nodes in the column-level lineage.

The scheduler and wrapper order is:

```text
extract_loan_accounts
extract_payments
  -> cdc_loan_balances (side branch) and rollup_payments
  -> compute_outstanding_balance
  -> enrich_dimensions
  -> load_loan_portfolio_mart
```

The JIL conditions require both extraction jobs before their corresponding
CDC/rollup jobs, both CDC and rollup before balance computation, then
enrichment, then mart load. The shell wrapper invokes the extraction calls
sequentially, followed by the same graph stages.

## Findings and unresolved references

| Finding | Treatment |
|---|---|
| `extract_loan_accounts` `INPUT_TABLE.record_format` says `dml/loan_account_snapshot.dml`, while the reformat input says `dml/loan_account.dml`. | Followed the reformat input and XFR `in.*` assignments for source-column lineage; retained the inconsistency as a finding. |
| `cdc_loan_balances` is not consumed by `compute_outstanding_balance`. | Excluded CDC from the target balance chain. |
| `xfr/cdc_loan_balances.xfr` references `old.as_of_date`/`new.as_of_date`, absent from the snapshot DML. | Side-branch issue; does not affect the target chain. |
| `PAYMENT_TXN.PAYMENT_DATE` is not in the final arithmetic. | Retained because it is sorted and aggregated into `payment_rollup.payment_as_of_date`, and the answer key expects it as a source node. |
| Borrower/product/branch inputs are table-level enrichment dependencies. | No column-level edge to `OUTSTANDING_LOAN_BALANCE` because the enrichment XFR sources that field only from `balance.*`. |

All graph-referenced DML, XFR, PSET, and SQL paths used by this chain resolve
on disk. Embedded account and payment SQL reconcile with their companion SQL.

## GATE 1: validator and answer-key comparison

The structural validator command is:

```bash
python tools/validate_expected_lineage.py
```

**Result:** `expected lineage answer key is structurally valid`.

The generated `analysis/LINEAGE.json` preserves the answer key's seven source
nodes and its six major terminal hops, while adding the intermediate hops
required by this task:

- source-to-`loan_account_snapshot.*` direct maps;
- source-to-`payment_txn.*` maps, including the posted-payment conditional;
- `payment_txn.*` to `payment_rollup.*` initialization/accumulation;
- `acct.*`/`payments.*` join-alias carry-forward into `loan_balance_calc.*`;
- exact accrued-interest and outstanding-balance arithmetic;
- enrichment carry-forward;
- mart-load `UPSERT`.

The explicit comparison result is:

| Comparison area | Result |
|---|---|
| Source nodes | **7/7 match**, including the answer key's `PAYMENT_TXN.PAYMENT_DATE` support node |
| Rollup principal hop | **Match**: `payment_txn.principal_component` -> `payment_rollup.cumulative_principal_paid` |
| Rollup write-off hop | **Match**: `payment_txn.written_off_amount` -> `payment_rollup.written_off_amount` |
| Accrued-interest hop | **Semantic match**; generated lineage preserves `acct.*` aliases and the exact `round(..., 2)` expression, while the answer key uses a normalized expression without aliases/rounding |
| Outstanding-balance hop | **Semantic match**; generated lineage preserves `out.*` references and the exact `round(..., 2)` expression, while the answer key uses normalized `loan_balance_calc.*` names |
| Enrichment hop | **Match**: `loan_balance_calc.outstanding_loan_balance` -> `loan_portfolio_mart.outstanding_loan_balance` |
| Mart-load hop | **Qualified-name discrepancy only**: generated output is `TERADATA_DW.LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE`; answer key output is `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE`. The XFR assignment and target table/column are the same. |
| Hop cardinality | Answer key has 6 major hops; generated JSON has 17 explicit hops to preserve all required intermediate fields and source-to-stage maps |

Therefore, there are no missing source nodes or missing semantic lineage
stages. The only literal differences are the answer key's normalized formula
notation, its unqualified final output name, and the additional explicit
intermediate hops required by this analysis.

## Deliverables

- `analysis/LINEAGE.json`
- `analysis/LINEAGE.md`
