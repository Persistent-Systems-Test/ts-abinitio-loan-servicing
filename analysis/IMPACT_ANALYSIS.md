# Impact analysis: rename `PAYMENT_TXN.PRINCIPAL_COMPONENT`

## Change definition

Rename the Oracle source column `PAYMENT_TXN.PRINCIPAL_COMPONENT` to
`PAYMENT_TXN.PRINCIPAL_PAID_AMOUNT`. This analysis describes the static
impact; it does not apply the change to source artifacts.

## Direct impacts

| Artifact | Why it is directly impacted |
|---|---|
| `sql/oracle/loan_servicing_schema.sql` | Defines the `PAYMENT_TXN` column and must rename its DDL attribute. |
| `sql/oracle/extract_payments.sql` | Selects `PRINCIPAL_COMPONENT`; the SELECT must use `PRINCIPAL_PAID_AMOUNT`. |
| `graphs/extract_payments.mp` | Embeds the payment SELECT and declares the input/output port record format, so both the embedded SELECT and port metadata must reflect the renamed field. |
| `xfr/extract_payments.xfr` | Currently maps `out.principal_component :: in.principal_component`; the input and output field reference must be renamed. |
| `dml/payment_txn.dml` | Defines the staging record field and must rename `principal_component`. |
| `graphs/rollup_payments.mp` | Reads `dml/payment_txn.dml`; its payment input remains grouped by `loan_id`, but the input record definition now contains the renamed field. |
| `xfr/rollup_payments.xfr` | Its initialization and accumulation expressions currently read `in.principal_component`; both must read the renamed field. |

`dml/payment_rollup.dml` keeps its field name
`cumulative_principal_paid`. Its semantic source dependency changes because
the rollup now sums `principal_paid_amount`, but the output field name does
not change.

## Downstream impacts

These are transitive, value-level impacts from the rollup output onward, not
additional field-name renames:

1. `payment_rollup.cumulative_principal_paid` changes in value because it
   aggregates the renamed payment source field.
2. `loan_balance_calc.cumulative_principal_paid` changes in
   `compute_outstanding_balance`.
3. `loan_balance_calc.outstanding_loan_balance` changes because the balance
   formula consumes that cumulative payment value.
4. `loan_portfolio_mart.outstanding_loan_balance` changes through
   `enrich_dimensions`.
5. `TERADATA_DW.LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` changes through
   `load_loan_portfolio_mart`.
6. Any report, business document, or downstream consumer using the mart
   balance must be regenerated or revalidated.

The downstream field names do not change: only the extract payment layer's
source/staging field is renamed. The values and lineage semantics downstream
depend on the renamed source.

## Non-impacts

The following paths do not reference `PRINCIPAL_COMPONENT` and are not
impacted by this rename:

- **`LOAN_ACCOUNT.ORIGINAL_PRINCIPAL` path:** account extraction and the
  original-principal carry-forward are independent of payment principal
  component naming.
- **Interest-rate/accrued-interest path:** annual interest rate, origination
  date, and snapshot date drive accrued interest; none references the payment
  field.
- **Borrower dimension path:** borrower name and risk segment are looked up
  by `borrower_id`, independent of payment principal.
- **Branch dimension path:** branch code and region are looked up by
  `branch_id`, independent of payment principal.
- **Product dimension path:** product code and name are looked up by
  `product_id`, independent of payment principal.
- **`LOAN_DISBURSEMENT`:** this table is orphaned/unused in the analyzed flow
  and does not reach the mart or reference `PRINCIPAL_COMPONENT`.

## Recommended validation

After an implementation (not performed here):

1. Run `python tools/validate_expected_lineage.py`.
2. Re-review `graphs/extract_payments.mp`,
   `xfr/extract_payments.xfr`, `dml/payment_txn.dml`,
   `graphs/rollup_payments.mp`, and `xfr/rollup_payments.xfr`.
3. Regenerate and review business documentation and any downstream reports.
4. Update `expected/outstanding_loan_balance_lineage.json` if the rename is
   actually applied. Its answer key currently references
   `PAYMENT_TXN.PRINCIPAL_COMPONENT`; it is intentionally not modified by
   this analysis.

## Cross-check against `expected/impact_analysis_example.md`

This document aligns with every direct impact, downstream propagation, and
non-impact listed in the expected example. It adds the explicit distinction
between value-level downstream effects and unchanged downstream field names,
the orphaned `LOAN_DISBURSEMENT` note, and the recommended validation steps.
