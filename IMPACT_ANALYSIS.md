# Impact analysis: `PAYMENT_TXN.PRINCIPAL_COMPONENT` → `PAYMENT_TXN.PRINCIPAL_PAID_AMOUNT`

## Proposed change

Rename the Oracle source column `PAYMENT_TXN.PRINCIPAL_COMPONENT` to `PAYMENT_TXN.PRINCIPAL_PAID_AMOUNT`.

## Direct impacts

These artifacts contain the literal old name or must change textually because they bind to it.

| Artifact | Exact context |
|---|---|
| `sql/oracle/loan_servicing_schema.sql` | `PAYMENT_TXN` DDL, line 42: `PRINCIPAL_COMPONENT NUMBER(15,2) NOT NULL` |
| `sql/oracle/extract_payments.sql` | line 5 in the SELECT list: `PRINCIPAL_COMPONENT` |
| `graphs/extract_payments.mp` | inline SQL lines 11-17: `SELECT PAYMENT_ID, LOAN_ID, PAYMENT_DATE, PRINCIPAL_COMPONENT, ...`; component `oracle_input_payment_txn` lines 6-17; output `payment_staging_output` lines 26-28 uses `dml/payment_txn.dml` |
| `graphs/rollup_payments.mp` | lines 6-16 bind the rollup to `dml/payment_txn.dml`; the payment field rename changes the graph’s input schema contract |
| `dml/payment_txn.dml` | line 5: `decimal("15.2") principal_component;` |
| `xfr/extract_payments.xfr` | line 5: `out.principal_component :: in.principal_component;` |
| `xfr/rollup_payments.xfr` | lines 4 and 10: `out.cumulative_principal_paid :: ... in.principal_component` |
| `LINEAGE.json`, `LINEAGE.md`, `README.md` | documentation/lineage artifacts that explicitly name `PAYMENT_TXN.PRINCIPAL_COMPONENT` |
| `expected/outstanding_loan_balance_lineage.json`, `expected/impact_analysis_example.md`, `tools/validate_expected_lineage.py` | answer-key and validator artifacts that encode the old name and would need refresh if the rename lands |

### Notes on `graphs/extract_payments.mp`

`graphs/extract_payments.mp` is directly affected in two ways:

1. its embedded SQL selects `PRINCIPAL_COMPONENT` inline, and
2. its `INPUT_TABLE`/`OUTPUT_FILE` components are bound to `dml/payment_txn.dml`, so the renamed field changes the graph’s schema contract even though the graph text does not declare the output field name itself.

## Downstream impacts

These artifacts do not mention the literal source-column name, but their outputs depend on it through `payment_txn.principal_component` → `payment_rollup.cumulative_principal_paid` → `loan_balance_calc` → mart load.

| Artifact | Dependency path | Classification |
|---|---|---|
| `dml/payment_rollup.dml` | semantic source dependency changes from the renamed payment field | Downstream, validation-relevant |
| `xfr/compute_outstanding_balance.xfr` | consumes `payments.cumulative_principal_paid` and `payments.written_off_amount` to derive `loan_balance_calc.outstanding_loan_balance` | Downstream |
| `graphs/compute_outstanding_balance.mp` | consumes `loan_account_snapshot` + `payment_rollup` | Downstream, validation-relevant |
| `xfr/enrich_dimensions.xfr` | carries `balance.outstanding_loan_balance` into the mart-shaped record | Downstream |
| `graphs/enrich_dimensions.mp` | carries balance into the enriched mart record | Downstream, validation-relevant |
| `xfr/load_loan_portfolio_mart.xfr` | maps `in.outstanding_loan_balance` to `out.outstanding_loan_balance` | Downstream |
| `graphs/load_loan_portfolio_mart.mp` | final UPSERT into `TERADATA_DW.LOAN_PORTFOLIO_MART` | Downstream, validation-relevant |

### End-to-end dependency chain

`PAYMENT_TXN.PRINCIPAL_PAID_AMOUNT`
→ `payment_txn.principal_component`
→ `payment_rollup.cumulative_principal_paid`
→ `loan_balance_calc.cumulative_principal_paid`
→ `loan_balance_calc.outstanding_loan_balance`
→ `loan_portfolio_mart.outstanding_loan_balance`
→ `TERADATA_DW.LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE`

The change also flows through the companion balance terms:

- `LOAN_ACCOUNT.ORIGINAL_PRINCIPAL`
- `LOAN_ACCOUNT.ANNUAL_INTEREST_RATE`
- `LOAN_ACCOUNT.ORIGINATION_DATE`
- `LOAN_ACCOUNT.SNAPSHOT_DATE`
- `PAYMENT_TXN.WRITTEN_OFF_AMOUNT`

## Non-impacts

These artifacts are not textually or semantically affected by the rename:

- `graphs/extract_loan_accounts.mp`
- `xfr/extract_loan_accounts.xfr`
- `graphs/cdc_loan_balances.mp`
- `xfr/cdc_loan_balances.xfr`
- `sql/oracle/extract_borrower.sql`
- `sql/teradata/read_reference_dimensions.sql`
- `sql/teradata/reference_and_mart.sql` except for the final mart column, whose value changes only through the downstream load
- branch/product reference paths and logic

## Recommended validation

1. Update the source DDL, extraction SQL, payment DML, and payment normalization transform.
2. Regression-test `rollup_payments` to confirm `payment_rollup.cumulative_principal_paid` and `payment_rollup.written_off_amount` are unchanged except for the renamed field.
3. Recompute `compute_outstanding_balance` and reconcile `loan_balance_calc.outstanding_loan_balance`.
4. Reconcile `TERADATA_DW.LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` against the current mart.
5. Refresh `LINEAGE.json`, `LINEAGE.md`, `README.md`, `expected/outstanding_loan_balance_lineage.json`, `expected/impact_analysis_example.md`, and `tools/validate_expected_lineage.py`.

## Cross-check against `expected/impact_analysis_example.md`

### Agreements

- The example’s direct-impact list matches the core runtime changes:
  - `sql/oracle/loan_servicing_schema.sql`
  - `sql/oracle/extract_payments.sql`
  - `graphs/extract_payments.mp`
  - `xfr/extract_payments.xfr`
  - `graphs/rollup_payments.mp`
  - `xfr/rollup_payments.xfr`
  - `dml/payment_txn.dml`
  - `dml/payment_rollup.dml` as a semantic dependency
- The example’s downstream impacts also match the lineage path through rollup, balance calculation, enrichment, and mart load.

### Differences / additions

- This analysis additionally flags documentation and validation artifacts that mention the old name:
  - `LINEAGE.json`
  - `LINEAGE.md`
  - `README.md`
  - `expected/outstanding_loan_balance_lineage.json`
  - `expected/impact_analysis_example.md`
  - `tools/validate_expected_lineage.py`
- I classify `graphs/compute_outstanding_balance.mp`, `graphs/enrich_dimensions.mp`, and `graphs/load_loan_portfolio_mart.mp` as downstream/validation-relevant rather than directly textually impacted, because they do not contain the literal source column name; their contracts change through the referenced DML and upstream outputs.
