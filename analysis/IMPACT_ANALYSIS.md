# Impact analysis: `PAYMENT_TXN.PRINCIPAL_COMPONENT` → `PAYMENT_TXN.PRINCIPAL_PAID_AMOUNT`

## Proposed change

Rename the Oracle source column:

```text
PAYMENT_TXN.PRINCIPAL_COMPONENT
```

to:

```text
PAYMENT_TXN.PRINCIPAL_PAID_AMOUNT
```

This is a pure rename from the perspective of value semantics, but it changes
every artifact that names or maps the field.

## Direct impacts

### 1) `sql/oracle/loan_servicing_schema.sql`

Affected column definition:

```text
  PAYMENT_ID NUMBER(12) PRIMARY KEY,
  LOAN_ID NUMBER(10) NOT NULL,
  PAYMENT_DATE DATE NOT NULL,
  PRINCIPAL_COMPONENT NUMBER(15,2) NOT NULL,
  INTEREST_COMPONENT NUMBER(15,2) NOT NULL,
```

Impact: rename the table column definition from `PRINCIPAL_COMPONENT` to
`PRINCIPAL_PAID_AMOUNT`.

### 2) `sql/oracle/extract_payments.sql`

Exact SELECT list:

```text
SELECT
    PAYMENT_ID,
    LOAN_ID,
    PAYMENT_DATE,
    PRINCIPAL_COMPONENT,
    INTEREST_COMPONENT,
    WRITTEN_OFF_AMOUNT,
    PAYMENT_STATUS
FROM PAYMENT_TXN
WHERE PAYMENT_DATE <= :AS_OF_DATE
  AND PAYMENT_STATUS = 'POSTED';
```

Impact: update the SELECT list to project the renamed source column.

### 3) `graphs/extract_payments.mp`

Embedded SQL:

```text
SELECT PAYMENT_ID, LOAN_ID, PAYMENT_DATE, PRINCIPAL_COMPONENT,
       INTEREST_COMPONENT, WRITTEN_OFF_AMOUNT, PAYMENT_STATUS
FROM PAYMENT_TXN
WHERE PAYMENT_DATE <= :AS_OF_DATE
  AND PAYMENT_STATUS = 'POSTED'
```

Graph metadata:

```text
component oracle_input_payment_txn = INPUT_TABLE {
  database = "ORACLE_LOAN_SERVICING";
  table = "PAYMENT_TXN";
  record_format = "dml/payment_txn.dml";
  sql_file = "sql/oracle/extract_payments.sql";
```

Impact: update the embedded SELECT to the renamed column. The component's
schema metadata remains tied to `dml/payment_txn.dml`, so the rename also
changes the field name that the output port carries.

### 4) `dml/payment_txn.dml`

Current field declaration:

```text
  decimal("15.2") principal_component;
```

Impact: rename the field to `principal_paid_amount` in the DML layout.

### 5) `xfr/extract_payments.xfr`

Exact mapping expression:

```text
out.principal_component :: in.principal_component;
```

Impact: rename both sides of the mapping to the new field name.

## Downstream impacts

### 1) `xfr/rollup_payments.xfr` and `graphs/rollup_payments.mp`

Rollup transform excerpt:

```text
out.cumulative_principal_paid :: in.principal_component;
...
out.cumulative_principal_paid :: out.cumulative_principal_paid + in.principal_component;
```

Rollup graph excerpt:

```text
component payment_rollup = ROLLUP {
  key = "loan_id";
  transform = "xfr/rollup_payments.xfr";
  output_record_format = "dml/payment_rollup.dml";
}
```

Path impact:

```text
PAYMENT_TXN.PRINCIPAL_COMPONENT
-> extract_payments.xfr
-> payment_txn.principal_component
-> rollup_payments.xfr
-> payment_rollup.cumulative_principal_paid
```

The accumulation logic must be updated to the renamed input field, but the
aggregate field name remains `cumulative_principal_paid`.

### 2) `dml/payment_rollup.dml`

Relevant fields:

```text
  decimal("15.2") cumulative_principal_paid;
  decimal("15.2") cumulative_interest_paid;
  decimal("15.2") written_off_amount;
```

Impact: the layout itself does not rename `cumulative_principal_paid`, but its
semantic source dependency changes because the rollup input field name changes.

### 3) `xfr/compute_outstanding_balance.xfr` and `graphs/compute_outstanding_balance.mp`

Exact balance transform lines:

```text
out.cumulative_principal_paid :: payments.cumulative_principal_paid;
...
out.outstanding_loan_balance :: round(
    out.original_principal
    - out.cumulative_principal_paid
    + out.accrued_interest
    - out.written_off_amount, 2);
```

Graph wiring:

```text
component join_account_payments = JOIN {
  key = "loan_id";
  left = account_snapshot_input.out;
  right = payment_rollup_input.out;
  join_type = "left_outer";
}
```

Path impact:

```text
PAYMENT_TXN.PRINCIPAL_COMPONENT
-> payment_txn.principal_component
-> payment_rollup.cumulative_principal_paid
-> loan_balance_calc.cumulative_principal_paid
-> loan_balance_calc.outstanding_loan_balance
```

The renamed source changes the balance calculation only through the payment
rollup branch.

### 4) `dml/loan_balance_calc.dml`

Relevant fields:

```text
  decimal("15.2") original_principal;
  decimal("15.2") cumulative_principal_paid;
  decimal("15.2") accrued_interest;
  decimal("15.2") written_off_amount;
  decimal("15.2") outstanding_loan_balance;
```

Impact: no field rename in this DML, but the `cumulative_principal_paid` and
`outstanding_loan_balance` values are downstream of the renamed payment source.

### 5) `xfr/enrich_dimensions.xfr` and `graphs/enrich_dimensions.mp`

Exact carry-forward mapping:

```text
out.outstanding_loan_balance :: balance.outstanding_loan_balance;
```

Graph excerpt:

```text
component enrich_join = JOIN {
  keys = "loan_id=loan_id, borrower_id=borrower_id, product_id=product_id, branch_id=branch_id";
  transform = "xfr/enrich_dimensions.xfr";
  output_record_format = "dml/loan_portfolio_mart.dml";
}
```

Path impact:

```text
payment_rollup.cumulative_principal_paid
-> loan_balance_calc.outstanding_loan_balance
-> loan_portfolio_mart.outstanding_loan_balance
```

The rename propagates through the carried balance field without changing the
dimension join logic.

### 6) `xfr/load_loan_portfolio_mart.xfr` and `graphs/load_loan_portfolio_mart.mp`

Exact load mapping:

```text
out.outstanding_loan_balance :: in.outstanding_loan_balance;
```

Graph INSERT target:

```text
INSERT INTO LOAN_PORTFOLIO_MART
...
       OUTSTANDING_LOAN_BALANCE, BALANCE_AS_OF_DATE, ACCOUNT_STATUS)
VALUES (:LOAN_ID, :BORROWER_ID, :BORROWER_NAME, :RISK_SEGMENT, :PRODUCT_CODE,
        :PRODUCT_NAME, :BRANCH_CODE, :BRANCH_REGION, :ORIGINAL_PRINCIPAL,
        :CUMULATIVE_PRINCIPAL_PAID, :ACCRUED_INTEREST, :WRITTEN_OFF_AMOUNT,
        :OUTSTANDING_LOAN_BALANCE, :BALANCE_AS_OF_DATE, :ACCOUNT_STATUS)
```

Path impact:

```text
loan_portfolio_mart.outstanding_loan_balance
-> LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE
```

The final mart value changes because its upstream payment aggregate changed.

## Non-impacts

The following are not directly changed by this rename because they do not
reference `PRINCIPAL_COMPONENT`:

- `graphs/cdc_loan_balances.mp`
- `xfr/cdc_loan_balances.xfr`
- `dml/loan_account.dml`
- `dml/loan_account_snapshot.dml`
- `xfr/extract_loan_accounts.xfr`
- `graphs/extract_loan_accounts.mp`
- `sql/oracle/extract_loan_accounts.sql`
- borrower, product, and branch dimension paths in `graphs/enrich_dimensions.mp`
- all other mart columns in `dml/loan_portfolio_mart.dml` and
  `graphs/load_loan_portfolio_mart.mp`
- `psets/*.pset`
- `scripts/*.ksh`
- `scheduler/loan_servicing.jil`

The CDC branch is especially a non-impact because it is not consumed by
`compute_outstanding_balance`.

## Recommended validation steps

1. Update the Oracle schema, extraction SQL, graph embedded SQL, DML, and XFR
   mappings consistently to `PRINCIPAL_PAID_AMOUNT`.
2. Re-run the static lineage comparison for `OUTSTANDING_LOAN_BALANCE` to
   ensure the only semantic change is the renamed payment input.
3. Re-check `payment_rollup.cumulative_principal_paid`,
   `loan_balance_calc.outstanding_loan_balance`, and
   `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE`.
4. Re-validate any documentation or impact-analysis deliverables that name the
   payment principal field.

## Cross-check against `expected/impact_analysis_example.md`

Agreement:

- The proposed change matches the answer key exactly.
- The direct-impact set matches: schema, extraction SQL, embedded SQL, DML,
  extract XFR, rollup graph, rollup XFR, and the payment rollup DML dependency.
- The downstream-impact set matches: payment rollup, balance calculation,
  enrichment carry-forward, and final mart load.
- The non-impact narrative matches, including borrower/product/branch paths
  and the CDC side branch.

Discrepancies:

- This analysis spells out exact source lines and expressions from the checked-in
  artifacts; the example answer key is higher-level and does not quote the
  source lines.
- This analysis explicitly lists `graphs/cdc_loan_balances.mp` / `xfr/cdc_loan_balances.xfr`
  as non-impacts, while the example answer key groups the unaffected paths more
  broadly.

No disagreement was found in the actual impact scope.
