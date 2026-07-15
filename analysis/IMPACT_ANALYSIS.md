# Impact Analysis — rename `PAYMENT_TXN.PRINCIPAL_COMPONENT` → `PAYMENT_TXN.PRINCIPAL_PAID_AMOUNT`

Static impact assessment derived from checked-in artifacts only. No live
database, no `air` runtime, no source artifact modified.

## 1. Change definition

Rename the Oracle source column `PAYMENT_TXN.PRINCIPAL_COMPONENT` to
`PAYMENT_TXN.PRINCIPAL_PAID_AMOUNT`.

This is a **pure rename** — a relabeling of an existing column. It is
**value-invariant**: no arithmetic, filter, aggregation, or business rule
changes, so every downstream numeric result (including
`OUTSTANDING_LOAN_BALANCE`) is unchanged in value. Only column **names and
references** must be updated so the pipeline keeps resolving the same data.

## 2. Direct impacts (artifacts that reference the object by name)

| # | Artifact | Required change |
|---|---|---|
| 1 | `sql/oracle/loan_servicing_schema.sql` | Rename the `PRINCIPAL_COMPONENT NUMBER(15,2) NOT NULL` column in the `PAYMENT_TXN` DDL to `PRINCIPAL_PAID_AMOUNT`. |
| 2 | `sql/oracle/extract_payments.sql` | Change the selected column `PRINCIPAL_COMPONENT` to `PRINCIPAL_PAID_AMOUNT` (add an alias if the staging field name is to be preserved). |
| 3 | `graphs/extract_payments.mp` | Update the embedded `sql = << ... >>` `SELECT` list and the output-port record metadata to the renamed column. |
| 4 | `xfr/extract_payments.xfr` | Update the mapping `out.principal_component :: in.principal_component` so the input side references the renamed field (`in.principal_paid_amount`). |
| 5 | `dml/payment_txn.dml` | Rename the `decimal("15.2") principal_component;` field if the staging record is renamed to follow the source. |
| 6 | `graphs/rollup_payments.mp` | Grouping stays on `loan_id`; but its `payment_txn` record input must use the renamed DML field. |
| 7 | `xfr/rollup_payments.xfr` | Update the accumulation expressions that read the payment principal field (`out.cumulative_principal_paid :: in.principal_component` init + accumulate) to the renamed input. |
| 8 | `dml/payment_rollup.dml` | Field name `cumulative_principal_paid` is unchanged, but its **semantic source dependency** now points at the renamed source column. |

**Scope note:** whether the staging field in `dml/payment_txn.dml` and the XFR
`out.principal_component` output are also renamed is a design choice. If only
the Oracle column is renamed, changes #1–#4 are mandatory and a SQL alias
(`PRINCIPAL_PAID_AMOUNT AS PRINCIPAL_COMPONENT`) can shield the staging layer.
Renaming end-to-end additionally requires #5–#8.

## 3. Downstream impacts (transitive, through lineage)

These are reached only via the chain; they carry the renamed value forward:

1. `payment_rollup.cumulative_principal_paid` — SUM of the renamed source field
   (`rollup_payments`).
2. `loan_balance_calc.cumulative_principal_paid` — carried in
   `compute_outstanding_balance` via `payments.cumulative_principal_paid`.
3. `loan_balance_calc.outstanding_loan_balance` — derived in
   `xfr/compute_outstanding_balance.xfr`
   (`original_principal - cumulative_principal_paid + accrued_interest - written_off_amount`).
4. `loan_portfolio_mart.outstanding_loan_balance` — carried through
   `enrich_dimensions`.
5. `TERADATA_DW.LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` and
   `CUMULATIVE_PRINCIPAL_PAID` — populated by the final `load_loan_portfolio_mart`
   UPSERT.
6. Any report or business documentation consuming the mart balance / cumulative
   principal (e.g. `analysis/BUSINESS_DOCUMENTATION.md`,
   `expected/outstanding_loan_balance_lineage.json` references) must be
   regenerated / re-reviewed for the new source-column name.

All downstream effects are **name/metadata propagation only**; values are
unchanged because the rename does not alter the summed data or the formula.

## 4. Non-impacts (paths that do NOT depend on the changed object)

- `LOAN_ACCOUNT.ORIGINAL_PRINCIPAL` and the principal carry into the balance.
- `LOAN_ACCOUNT.ANNUAL_INTEREST_RATE`, `ORIGINATION_DATE`, `SNAPSHOT_DATE` and
  the `accrued_interest` computation.
- `PAYMENT_TXN.WRITTEN_OFF_AMOUNT`, `INTEREST_COMPONENT`, `PAYMENT_DATE`,
  `PAYMENT_STATUS` (independent payment fields).
- Borrower / product / branch dimension paths in `enrich_dimensions`
  (`BORROWER`, `PRODUCT_DIM`, `BRANCH_DIM`).
- The `cdc_loan_balances` side branch (unconsumed; does not carry the payment
  principal into the mart).
- `LOAN_DISBURSEMENT` extract and `RATE_INDEX` (not referenced by any graph).
- Rollup fields `cumulative_interest_paid` / `payment_as_of_date` (not part of
  the balance).

A source rename does **not** affect the interest-rate, borrower, branch, or
product paths — no evidence links them to `PRINCIPAL_COMPONENT`.

## 5. Recommended validation (after the change)

1. `python tools/validate_expected_lineage.py` — answer-key structure intact.
2. Re-run the lineage extraction and `analysis/verify_against_answer_key.py`;
   confirm the renamed source node still resolves through all 6 hops.
3. Grep the estate for any remaining `PRINCIPAL_COMPONENT` reference across
   `sql/`, `graphs/`, `xfr/`, `dml/` to catch missed spots.
4. Re-check embedded-SQL vs `sql_file` reconciliation for `extract_payments`.
5. Row/column reconciliation of `payment_rollup.cumulative_principal_paid` and
   mart `OUTSTANDING_LOAN_BALANCE` before/after — totals must be **identical**
   (value-invariant rename).
6. Regenerate `analysis/LINEAGE.*` and `analysis/BUSINESS_DOCUMENTATION.md`.

## 6. Cross-check against `expected/impact_analysis_example.md`

**Agreement:** the analysis reproduces every item of the answer key — all 8
direct impacts (schema DDL, extraction SQL, embedded SELECT + output port, XFR
mapping, rollup graph input, rollup XFR accumulation, `payment_txn.dml` field,
and the unchanged-name-but-changed-semantics `payment_rollup.dml`) and all 6
downstream impacts (`payment_rollup.cumulative_principal_paid` →
`loan_balance_calc.cumulative_principal_paid` → derived
`outstanding_loan_balance` → `loan_portfolio_mart.outstanding_loan_balance` →
`LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` → dependent docs/reports). The
non-impact statement matches: original-principal, interest-rate, borrower,
branch, and product paths are not directly changed.

**Additions beyond the answer key (not contradictions):** this report also
flags value-invariance explicitly, the SQL-alias option for shielding the
staging layer, the CDC side branch / disbursement / rate-index as non-impacts,
and concrete post-change validation steps.
