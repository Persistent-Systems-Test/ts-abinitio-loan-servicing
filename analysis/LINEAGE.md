# OUTSTANDING_LOAN_BALANCE lineage

**Target:** `TERADATA_DW.LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE`  
**Method:** static analysis of checked-in graph, XFR, DML, SQL, PSET, and orchestration artifacts. No database connection or Ab Initio runtime was used.

## Source-to-target narrative

The mart balance starts with the loan account's original principal and interest
dates/rate, plus posted payment principal and write-off amounts. Account data is
normalized into `loan_account_snapshot`; payment data is normalized into
`payment_txn` and rolled up by `loan_id` into `payment_rollup`. The balance graph
joins the account snapshot and payment rollup, calculates accrued interest and
the outstanding balance, and writes `loan_balance_calc`. Dimension enrichment
carries the calculated balance into the pre-load mart record. The final UPSERT
maps it to `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE`.

The formula is:

`ORIGINAL_PRINCIPAL - CUMULATIVE_PRINCIPAL_PAID + ACCRUED_INTEREST - WRITTEN_OFF_AMOUNT`

## Table-level dependency inventory

| Graph | Reads | Writes | Join keys | Filters | Bind parameters |
|---|---|---|---|---|---|
| `extract_loan_accounts` | `ORACLE_LOAN_SERVICING.LOAN_ACCOUNT` joined to `BORROWER`, `LOAN_PRODUCT` | `loan_account_snapshot` | `BORROWER.BORROWER_ID = LOAN_ACCOUNT.BORROWER_ID`; `LOAN_PRODUCT.PRODUCT_ID = LOAN_ACCOUNT.PRODUCT_ID` | `LOAN_ACCOUNT.SNAPSHOT_DATE = :BATCH_DATE`; `LOAN_ACCOUNT.ACCOUNT_STATUS IN ('OPEN','DELINQUENT')` | `:BATCH_DATE` |
| `extract_payments` | `ORACLE_LOAN_SERVICING.PAYMENT_TXN` | `payment_txn (normalized)` | — | `PAYMENT_DATE <= :AS_OF_DATE`; `PAYMENT_STATUS = 'POSTED'` | `:AS_OF_DATE` |
| `cdc_loan_balances` | `loan_account_snapshot (previous + current)` | `loan_account_cdc` | compare-by-key `loan_id` | — | — |
| `rollup_payments` | `payment_txn (normalized)` | `payment_rollup` | group by `loan_id`; sort `loan_id, payment_date, payment_id` | — | — |
| `compute_outstanding_balance` | `loan_account_snapshot + payment_rollup` | `loan_balance_calc` | `loan_id` (left outer: account snapshot left, payment rollup right) | — | — |
| `enrich_dimensions` | `loan_balance_calc + BORROWER + PRODUCT_DIM + BRANCH_DIM` | `loan_portfolio_mart (pre-load)` | `loan_id=loan_id`; `borrower_id=borrower_id`; `product_id=product_id`; `branch_id=branch_id` | `BRANCH_DIM.EFFECTIVE_DATE <= :AS_OF_DATE` | `:AS_OF_DATE` |
| `load_loan_portfolio_mart` | `loan_portfolio_mart (pre-load)` | `TERADATA_DW.LOAN_PORTFOLIO_MART` | — | — | all mart columns bound as `:COLUMN` | 

Each graph uses the corresponding PSET and XFR listed in `LINEAGE.json`.
The CDC graph is a scheduling predecessor but is not a data-lineage
predecessor for this target.

## Column-level mapping

| From | To | Graph | Transform | Hop type | Rule/formula |
|---|---|---|---|---|---|
| `LOAN_ACCOUNT.ORIGINAL_PRINCIPAL` | `loan_account_snapshot.original_principal` | `extract_loan_accounts` | `xfr/extract_loan_accounts.xfr` | direct map | `out.original_principal :: in.original_principal` |
| `LOAN_ACCOUNT.ANNUAL_INTEREST_RATE` | `loan_account_snapshot.annual_interest_rate` | `extract_loan_accounts` | `xfr/extract_loan_accounts.xfr` | direct map | `out.annual_interest_rate :: in.annual_interest_rate` |
| `LOAN_ACCOUNT.ORIGINATION_DATE` | `loan_account_snapshot.origination_date` | `extract_loan_accounts` | `xfr/extract_loan_accounts.xfr` | direct map | `out.origination_date :: in.origination_date` |
| `LOAN_ACCOUNT.SNAPSHOT_DATE` | `loan_account_snapshot.snapshot_date` | `extract_loan_accounts` | `xfr/extract_loan_accounts.xfr` | direct map | `out.snapshot_date :: in.snapshot_date` |
| `PAYMENT_TXN.PRINCIPAL_COMPONENT` | `payment_txn.principal_component` | `extract_payments` | `xfr/extract_payments.xfr` | direct map | `out.principal_component :: in.principal_component` |
| `PAYMENT_TXN.PAYMENT_DATE` | `payment_txn.payment_date` | `extract_payments` | `xfr/extract_payments.xfr` | direct map | `out.payment_date :: in.payment_date` |
| `PAYMENT_TXN.WRITTEN_OFF_AMOUNT` | `payment_txn.written_off_amount` | `extract_payments` | `xfr/extract_payments.xfr` | conditional map | `out.written_off_amount :: if (in.payment_status == "POSTED") in.written_off_amount else 0` |
| `payment_txn.principal_component` | `payment_rollup.cumulative_principal_paid` | `rollup_payments` | `xfr/rollup_payments.xfr` | aggregation (rollup) | `init: out.cumulative_principal_paid :: in.principal_component; accumulate: out.cumulative_principal_paid :: out.cumulative_principal_paid + in.principal_component (grouped by loan_id)` |
| `payment_txn.payment_date` | `payment_rollup.cumulative_principal_paid` | `rollup_payments` | `xfr/rollup_payments.xfr` | ordering key | `rollup sort/order key: SORT key loan_id, payment_date, payment_id; also out.payment_as_of_date :: max(out.payment_as_of_date, in.payment_date)` |
| `payment_txn.written_off_amount` | `payment_rollup.written_off_amount` | `rollup_payments` | `xfr/rollup_payments.xfr` | aggregation (rollup) | `init: out.written_off_amount :: in.written_off_amount; accumulate: out.written_off_amount :: out.written_off_amount + in.written_off_amount (grouped by loan_id)` |
| `loan_account_snapshot.original_principal` | `loan_balance_calc.original_principal` | `compute_outstanding_balance` | `xfr/compute_outstanding_balance.xfr` | carry-forward | `out.original_principal :: acct.original_principal (acct = left JOIN port = loan_account_snapshot)` |
| `payment_rollup.cumulative_principal_paid` | `loan_balance_calc.cumulative_principal_paid` | `compute_outstanding_balance` | `xfr/compute_outstanding_balance.xfr` | carry-forward | `out.cumulative_principal_paid :: payments.cumulative_principal_paid (payments = right JOIN port = payment_rollup)` |
| `payment_rollup.written_off_amount` | `loan_balance_calc.written_off_amount` | `compute_outstanding_balance` | `xfr/compute_outstanding_balance.xfr` | carry-forward | `out.written_off_amount :: payments.written_off_amount` |
| `loan_account_snapshot.original_principal`, `loan_account_snapshot.annual_interest_rate`, `loan_account_snapshot.origination_date`, `loan_account_snapshot.snapshot_date` | `loan_balance_calc.accrued_interest` | `compute_outstanding_balance` | `xfr/compute_outstanding_balance.xfr` | arithmetic derivation | `round(acct.original_principal * acct.annual_interest_rate * (days_between(acct.origination_date, acct.snapshot_date) / 365.0), 2)` |
| `loan_balance_calc.original_principal`, `loan_balance_calc.cumulative_principal_paid`, `loan_balance_calc.accrued_interest`, `loan_balance_calc.written_off_amount` | `loan_balance_calc.outstanding_loan_balance` | `compute_outstanding_balance` | `xfr/compute_outstanding_balance.xfr` | arithmetic derivation | `round(out.original_principal - out.cumulative_principal_paid + out.accrued_interest - out.written_off_amount, 2)` |
| `loan_balance_calc.outstanding_loan_balance` | `loan_portfolio_mart.outstanding_loan_balance` | `enrich_dimensions` | `xfr/enrich_dimensions.xfr` | carry-forward | `out.outstanding_loan_balance :: balance.outstanding_loan_balance (balance = loan_balance_calc JOIN port)` |
| `loan_portfolio_mart.outstanding_loan_balance` | `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` | `load_loan_portfolio_mart` | `xfr/load_loan_portfolio_mart.xfr` | load (UPSERT) | `out.outstanding_loan_balance :: in.outstanding_loan_balance; UPSERT INTO LOAN_PORTFOLIO_MART key LOAN_ID` |

## Mermaid full-chain graph

```mermaid
flowchart TD
  n1["LOAN_ACCOUNT.ORIGINAL_PRINCIPAL"] --> n2["loan_account_snapshot.original_principal"]
  n2 --> n8["loan_balance_calc.original_principal"]
  n3["PAYMENT_TXN.PRINCIPAL_COMPONENT"] --> n4["payment_txn.principal_component"]
  n4 --> n5["payment_rollup.cumulative_principal_paid"]
  n25["PAYMENT_TXN.PAYMENT_DATE"] --> n26["payment_txn.payment_date"]
  n26 --> n5
  n5 --> n9["loan_balance_calc.cumulative_principal_paid"]
  n6["PAYMENT_TXN.WRITTEN_OFF_AMOUNT"] --> n7["payment_txn.written_off_amount"]
  n7 --> n10["payment_rollup.written_off_amount"]
  n10 --> n11["loan_balance_calc.written_off_amount"]
  n10 --> n13["loan_balance_calc.outstanding_loan_balance"]
  n1 --> n12["loan_balance_calc.accrued_interest"]
  n14["LOAN_ACCOUNT.ANNUAL_INTEREST_RATE"] --> n20["loan_account_snapshot.annual_interest_rate"]
  n20 --> n12
  n15["LOAN_ACCOUNT.ORIGINATION_DATE"] --> n22["loan_account_snapshot.origination_date"]
  n22 --> n12
  n16["LOAN_ACCOUNT.SNAPSHOT_DATE"] --> n24["loan_account_snapshot.snapshot_date"]
  n24 --> n12
  n2 --> n12
  n8 --> n13
  n9 --> n13
  n12 --> n13
  n11 --> n13
  n13 --> n17["loan_portfolio_mart.outstanding_loan_balance"]
  n17 --> n18["LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE"]
```

## Field-kind legend

| Kind | Meaning |
|---|---|
| Source column | Physical OLTP or reference-table column, such as `PAYMENT_TXN.PRINCIPAL_COMPONENT`. |
| Intermediate | A normalized, rolled-up, carried, enriched, or pre-load field. |
| Derived | A field calculated by an arithmetic or other transformation rule. |
| Runtime parameter | Execution metadata such as `AS_OF_DATE` or `BATCH_DATE`; not a source column. |

## Findings

| ID | Severity | Title | Detail |
|---|---|---|---|
| F1 | info | CDC is an unconsumed side branch | `cdc_loan_balances` reads previous/current `loan_account_snapshot` and writes `loan_account_cdc`, but `compute_outstanding_balance` reads `$LOAN_ACCOUNT_SNAPSHOT_PATH` (`loan_account/${AS_OF_DATE}`), not `$CDC_OUTPUT_PATH` (`loan_account_cdc/${AS_OF_DATE}`). CDC status is NOT wired into the `OUTSTANDING_LOAN_BALANCE` chain; it is a scheduling predecessor only. |
| F2 | warning | CDC XFR references a field absent from its DML | `xfr/cdc_loan_balances.xfr` reads `new.as_of_date` / `old.as_of_date`, but `dml/loan_account_snapshot.dml` declares `snapshot_date`, not `as_of_date`. Dangling reference in an unconsumed branch; not on the balance path. |
| F3 | warning | Inconsistent record-format labels in `extract_loan_accounts` | `oracle_input_loan_accounts.record_format = dml/loan_account_snapshot.dml`, but `reformat_account_snapshot.input_record_format = dml/loan_account.dml`. The XFR `in.*` fields (`loan_id..snapshot_date`, no payment totals) match `dml/loan_account.dml`, so `loan_account.dml` is the real reformat input; the INPUT_TABLE label is inconsistent. Lineage traced via `loan_account.dml`. |
| F4 | info | Dropped-then-re-sourced dimension columns | `extract_loan_accounts` SQL selects `BORROWER_NAME`, `POSTAL_CODE`, `RISK_SEGMENT`, `PRODUCT_CODE`, `PRODUCT_NAME`, `DEFAULT_INTEREST_RATE`, but `xfr/extract_loan_accounts.xfr` does NOT emit them. Borrower/product/branch attributes are re-sourced later in `enrich_dimensions` from `BORROWER`, `PRODUCT_DIM`, `BRANCH_DIM`. No lineage edge is recorded from the extract SELECT for those columns. |
| F5 | info | Join aliases bind by port, not by name | `compute_outstanding_balance` JOIN declares left=`account_snapshot_input.out`, right=`payment_rollup_input.out`, while XFR uses `acct.*` and `payments.*`. `enrich_dimensions` JOIN links named ports (`balance`/`borrower`/`product`/`branch`) and XFR uses those names. Aliases resolved via link ports before trusting names. |
| F6 | info | `LOAN_DISBURSEMENT` / `RATE_INDEX` unused on this path | `sql/oracle/extract_disbursements.sql` (`LOAN_DISBURSEMENT`) and Teradata `RATE_INDEX` exist in the estate but no graph consumes them into the mart. Not part of `OUTSTANDING_LOAN_BALANCE` lineage. |
| F7 | info | No templates/scaffold present | The attribute-lineage-analysis Skill references `templates/lineage_viz_template.html` and `templates/verify_against_answer_key.py`; neither exists in the repo. The interactive viz and answer-key verifier were authored from scratch under `analysis/`. |

## GATE 1 result

Both required static validators passed:

```text
python tools/validate_expected_lineage.py
expected lineage answer key is structurally valid

python analysis/verify_against_answer_key.py
PASS: canonical LINEAGE.json covers all 7 answer-key source nodes and all 6 answer-key hops
```

## GATE 2 result

**PASS.** In a real Chrome session with a genuine screen recording, all 7
source-column nodes, every intermediate/derived/target node, and a directed
edge were clicked. Every detail panel matched `LINEAGE.json` and the answer
key. The dangling-source-node defect was found and fixed. See
[analysis/BROWSER_TEST.md](BROWSER_TEST.md) for the click log and screenshots,
and [analysis/browser_test/gate2_lineage_viz_clickthrough.mp4](browser_test/gate2_lineage_viz_clickthrough.mp4)
for the recording.
