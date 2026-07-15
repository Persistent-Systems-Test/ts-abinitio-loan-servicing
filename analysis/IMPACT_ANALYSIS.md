# Impact analysis: rename `PAYMENT_TXN.PRINCIPAL_COMPONENT`

## Change definition

Rename `PAYMENT_TXN.PRINCIPAL_COMPONENT` to `PRINCIPAL_PAID_AMOUNT`. This is a
**VALUE-INVARIANT** pure rename: values and formulas do not change; only field
names and the references to those names change.

## Direct impacts

The following artifacts literally reference `PRINCIPAL_COMPONENT` and require
reference/schema updates:

1. `sql/oracle/loan_servicing_schema.sql` — DDL source-column definition.
2. `sql/oracle/extract_payments.sql` — embedded/source extraction SELECT.
3. `graphs/extract_payments.mp` — embedded SELECT and output-port metadata.
4. `xfr/extract_payments.xfr` — renamed input-field mapping.
5. `dml/payment_txn.dml` — normalized payment field declaration.
6. `graphs/rollup_payments.mp` — semantic payment-record input dependency.
7. `xfr/rollup_payments.xfr` — accumulation expression's input field.
8. `dml/payment_rollup.dml` — semantic source dependency; the field
   `payment_rollup.cumulative_principal_paid` does **not** change name.

These are direct impacts only: they are artifacts or references that name the
renamed source field (or, for the rollup record, directly consume its semantic
input). `rollup_payments` still groups by `loan_id`.

## Downstream impacts

The transitive path is:

`payment_rollup.cumulative_principal_paid`
→ `loan_balance_calc.cumulative_principal_paid`
(`compute_outstanding_balance`)
→ `loan_balance_calc.outstanding_loan_balance`
→ `loan_portfolio_mart.outstanding_loan_balance`
(`enrich_dimensions`)
→ `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE`
(`load_loan_portfolio_mart`)
→ any downstream report or business document.

The rename changes the semantic source reference feeding
`payment_rollup.cumulative_principal_paid`, but does not rename that rollup
output or any downstream field. Because this is VALUE-INVARIANT, all computed
balances remain unchanged when every reference is updated consistently.

## Non-impacts

The following paths do not directly reference `PRINCIPAL_COMPONENT` and are
not directly impacted:

- `LOAN_ACCOUNT.ORIGINAL_PRINCIPAL`.
- `LOAN_ACCOUNT.ANNUAL_INTEREST_RATE` and the accrued-interest path.
- Borrower, branch, and product dimension paths.
- The `written_off_amount` path.

## Recommended validation

1. Update the source DDL, payment extraction SQL/graph/XFR, payment DML, and
   rollup graph/XFR semantic references.
2. Confirm `payment_rollup.cumulative_principal_paid` retains its name and
   aggregation by `loan_id`.
3. Search all checked-in artifacts for the old name and review each remaining
   occurrence; expected documentation/history references should be classified.
4. Reconcile embedded extraction SQL with its companion SQL file.
5. Run structural and lineage answer-key checks, then execute representative
   payment-rollup and balance calculations in the owning runtime environment.
6. Compare pre- and post-rename outputs to prove VALUE-INVARIANT behavior.
7. Regenerate downstream reports/business documentation that consume the mart.

## Answer-key cross-check

This analysis agrees with `expected/impact_analysis_example.md` on the source
DDL, extraction SQL and graph, extraction XFR, payment DML, rollup graph/XFR
semantic dependency, unchanged `payment_rollup.cumulative_principal_paid`
name, downstream balance/enrichment/load/report impacts, and non-impacts.

The only additions are explicit VALUE-INVARIANT language, a stricter
direct-versus-transitive distinction, and the requested explicit listing of
`dml/payment_rollup.dml` as a semantic source dependency. No substantive
deviation from the answer key was found.
