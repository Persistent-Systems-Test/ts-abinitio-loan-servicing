# Impact analysis answer key

## Change

Rename `PAYMENT_TXN.PRINCIPAL_COMPONENT` to `PAYMENT_TXN.PRINCIPAL_PAID_AMOUNT`.

## Direct impacts

1. `sql/oracle/loan_servicing_schema.sql` must change the source column definition.
2. `sql/oracle/extract_payments.sql` must select the renamed column.
3. `graphs/extract_payments.mp` must update its embedded `SELECT` and its output port metadata.
4. `xfr/extract_payments.xfr` must map the renamed input field.
5. `graphs/rollup_payments.mp` continues to group by `loan_id`, but its payment record input must use the renamed DML field.
6. `xfr/rollup_payments.xfr` must update the accumulation expression.
7. `dml/payment_txn.dml` must rename the field.
8. `dml/payment_rollup.dml` is unchanged in name, but its semantic source dependency changes.

## Downstream impacts

1. `payment_rollup.cumulative_principal_paid` changes because it aggregates the renamed source field.
2. `loan_balance_calc.cumulative_principal_paid` changes in `compute_outstanding_balance`.
3. `xfr/compute_outstanding_balance.xfr` derives a changed `outstanding_loan_balance`.
4. `loan_portfolio_mart.outstanding_loan_balance` changes through `enrich_dimensions`.
5. `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` is affected by the final load.
6. Any report or business documentation consuming the mart balance must be regenerated.

## Non-impacts

The `LOAN_ACCOUNT.ORIGINAL_PRINCIPAL`, interest-rate, borrower, branch, and product paths are not directly changed by this rename.
