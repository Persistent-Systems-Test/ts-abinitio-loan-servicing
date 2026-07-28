# Synthetic Ab Initio Loan Servicing Estate

This repository is a synthetic, static-analysis estate for a BFSI retail loan-servicing data-lineage and impact-analysis proof of concept. It is deliberately self-contained: no live database, Ab Initio runtime, or customer data is required. The checked-in graph exports contain the SQL, component wiring, record-format references, and field-level transform expressions needed to analyze lineage from files alone.

## Architecture

```text
Oracle loan-servicing OLTP
  LOAN_ACCOUNT, BORROWER, LOAN_PRODUCT, LOAN_DISBURSEMENT, PAYMENT_TXN
             |
             v
Ab Initio graph exports (.mp) + DML + XFR transforms
  extract -> CDC/rollup -> balance calculation -> dimension enrichment
             |
             v
Teradata reference dimensions and reporting mart
  BRANCH_DIM, PRODUCT_DIM, RATE_INDEX
  LOAN_PORTFOLIO_MART
```

The estate has seven stages:

1. `graphs/extract_loan_accounts.mp` — Oracle account, borrower, and product extraction.
2. `graphs/extract_payments.mp` — Oracle posted-payment extraction.
3. `graphs/cdc_loan_balances.mp` — compare-by-key daily snapshot CDC.
4. `graphs/rollup_payments.mp` — payment aggregation by loan.
5. `graphs/compute_outstanding_balance.mp` — multi-hop balance derivation.
6. `graphs/enrich_dimensions.mp` — borrower, product, and branch enrichment.
7. `graphs/load_loan_portfolio_mart.mp` — Teradata mart upsert.

## Artifact map

| Directory | Contents |
|---|---|
| `graphs/` | Textual Ab Initio graph exports with components, ports, links, SQL, and references |
| `xfr/` | Field-level Ab Initio transform exports using `out.field :: expression` assignments |
| `dml/` | Ab Initio record layouts for source, intermediate, and mart records |
| `psets/` | Runtime parameters referenced by each graph |
| `scripts/` | KornShell wrappers and shared runtime environment |
| `scheduler/` | AutoSys JIL job box and dependency DAG |
| `sql/oracle/` | Source-table DDL and Oracle extraction SQL |
| `sql/teradata/` | Reference/mart DDL and Teradata reference SQL |
| `data/sample/` | Small deterministic flat-file samples matching the layouts |
| `expected/` | Hand-authored lineage and impact-analysis answer keys |
| `tools/` | Tiny answer-key validator; not a lineage extractor |

## OUTSTANDING_LOAN_BALANCE lineage story

The marquee mart column is calculated in `xfr/compute_outstanding_balance.xfr`:

```text
OUTSTANDING_LOAN_BALANCE
  = ORIGINAL_PRINCIPAL
  - CUMULATIVE_PRINCIPAL_PAID
  + ACCRUED_INTEREST
  - WRITTEN_OFF_AMOUNT
```

The field-level chain is intentionally multi-hop:

- `LOAN_ACCOUNT.ORIGINAL_PRINCIPAL` is selected by `extract_loan_accounts`, normalized into `loan_account_snapshot.original_principal`, and carried into `loan_balance_calc.original_principal`.
- `PAYMENT_TXN.PRINCIPAL_COMPONENT` is selected by `extract_payments`, then accumulated by `rollup_payments` into `payment_rollup.cumulative_principal_paid`.
- `PAYMENT_TXN.WRITTEN_OFF_AMOUNT` is carried through payment normalization and summed by `rollup_payments` into `payment_rollup.written_off_amount`.
- `LOAN_ACCOUNT.ANNUAL_INTEREST_RATE`, `LOAN_ACCOUNT.ORIGINATION_DATE`, and `LOAN_ACCOUNT.SNAPSHOT_DATE` feed the day-count accrued-interest expression.
- `compute_outstanding_balance` combines those intermediate fields into `loan_balance_calc.outstanding_loan_balance`.
- `enrich_dimensions` carries the calculated column to the mart-shaped record.
- `load_loan_portfolio_mart` maps it to `TERADATA_DW.LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE`.

`expected/outstanding_loan_balance_lineage.json` is the ground-truth answer key for this chain. `expected/impact_analysis_example.md` describes the expected downstream impact of renaming `PAYMENT_TXN.PRINCIPAL_COMPONENT`.

## INTEREST_RATE mart column

`LOAN_PORTFOLIO_MART.INTEREST_RATE` reports the account's contractual annual
rate alongside the balance. It is a carry-forward of
`LOAN_ACCOUNT.ANNUAL_INTEREST_RATE` — the same source column that feeds the
accrued-interest term of `OUTSTANDING_LOAN_BALANCE` — routed through
`loan_account_snapshot.annual_interest_rate`,
`loan_balance_calc.annual_interest_rate`, and
`loan_portfolio_mart.interest_rate`. No new extraction SQL is required; the
extract already selects the column.

## Static-analysis scope

The repository is designed for analysis of:

- graph and orchestration metadata;
- embedded Oracle and Teradata SQL;
- table and column dependencies;
- DML record layouts;
- XFR field-level transformation expressions;
- source-to-target and column-level lineage;
- schema-change impact analysis;
- business-friendly documentation generation.

No finished lineage extractor is included. The lineage and impact-analysis outputs are the work product expected from the analysis demo.

## Running the small validator

```bash
python tools/validate_expected_lineage.py
```

The `.mp` and `.xfr` files are textual exports for static analysis. They mimic the conventions used by Ab Initio graph and transform artifacts while remaining reviewable in source control. The shell scripts and JIL file document runtime execution but are not expected to run without an Ab Initio environment.

This estate is synthetic and intended solely for analysis, demonstration, and testing.
