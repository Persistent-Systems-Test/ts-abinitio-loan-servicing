# Browser test — `analysis/lineage_viz.html`

**Result: PASS** — every source node, every lineage hop, every intermediate/target node and
every context/parameter node was clicked in a live Chrome session and each detail panel was
checked against `analysis/LINEAGE.json`.

- Attribute under test: `TERADATA_DW.LOAN_PORTFOLIO_MART.INTEREST_RATE`
- Page opened as `file:///home/ubuntu/repos/ts-abinitio-loan-servicing/analysis/lineage_viz.html`
  (no server, no CDN — the page is self-contained)
- Screen recording: `analysis/browser_test/lineage_viz_clickthrough.mp4`
- Browser console: no errors or warnings

## Click-through log

| # | Clicked element | Panel evidence shown | Matches `LINEAGE.json` |
|---|---|---|---|
| 1 | `[S] LOAN_ACCOUNT.ANNUAL_INTEREST_RATE` node | `NUMBER(7,5) NOT NULL`, `sql/oracle/loan_servicing_schema.sql`, selected by `sql/oracle/extract_loan_accounts.sql`, filter `SNAPSHOT_DATE = :BATCH_DATE and ACCOUNT_STATUS IN ('OPEN','DELINQUENT')` | yes |
| 2 | Hop 1 edge `1 · direct map` | graph `extract_loan_accounts`, `xfr/extract_loan_accounts.xfr`, `out.annual_interest_rate :: in.annual_interest_rate;`, change: none required | yes |
| 3 | `[I] loan_account_snapshot.annual_interest_rate` node | `dml/loan_account_snapshot.dml — decimal("7.5")`, staging path `$LOAN_ACCOUNT_SNAPSHOT_PATH` | yes |
| 4 | Hop 2 edge `2 · direct map` | graph `compute_outstanding_balance`, `out.annual_interest_rate :: acct.annual_interest_rate;`, change: added | yes |
| 5 | `[I] loan_balance_calc.annual_interest_rate` node | `dml/loan_balance_calc.dml — decimal("7.5")`, join on `loan_id` (`left_outer`), alias `acct` | yes |
| 6 | Hop 3 edge `3 · carry-forward` | graph `enrich_dimensions`, `out.interest_rate :: balance.annual_interest_rate;`, change: added | yes |
| 7 | `[I] loan_portfolio_mart.interest_rate` node | `dml/loan_portfolio_mart.dml — decimal("7.5")`, note that `PRODUCT_DIM.DEFAULT_INTEREST_RATE` is **not** the source | yes |
| 8 | Hop 4 edge `4 · load (UPSERT)` | graph `load_loan_portfolio_mart`, `out.interest_rate :: in.interest_rate;`, change: rule + embedded INSERT lists + mart DDL | yes |
| 9 | `[T] LOAN_PORTFOLIO_MART.INTEREST_RATE` node | `TERADATA_DW`, `DECIMAL(7,5)`, `sql/teradata/reference_and_mart.sql`, `load_mode UPSERT` keyed on `LOAN_ID`, positioned right after `OUTSTANDING_LOAN_BALANCE` | yes |
| 10 | Context edge `arithmetic derivation (existing)` | accrued-interest formula, change: none | yes |
| 11 | `[fx] accrued_interest (existing)` node | pre-existing consumer of the same source column, unchanged | yes |
| 12 | Context edge `existing balance chain` | `outstanding_loan_balance = original_principal - cumulative_principal_paid + accrued_interest - written_off_amount`, verified against the answer key | yes |
| 13 | `[T] OUTSTANDING_LOAN_BALANCE (existing)` node | existing target, value-unchanged, `expected/outstanding_loan_balance_lineage.json` unmodified | yes |
| 14 | Context edge `runtime metadata (not lineage)` | `psets/*.pset` select business date / staging paths only | yes |
| 15 | `[P] BATCH_DATE / AS_OF_DATE` node | runtime parameter — metadata, never contributes a value to `INTEREST_RATE` | yes |

Final footer state: `Visited 15 of 15 walkthrough items · 4 lineage hops · 1 source column ·
answer key expected/outstanding_loan_balance_lineage.json unmodified`.

## Screenshots

Source node selected:

![Source node](browser_test/01_source_node.png)

Target node selected:

![Target node](browser_test/02_target_node.png)

All 15 walkthrough items visited:

![All items visited](browser_test/03_all_items_visited.png)

## Gate 1 (re-run alongside this test)

```
$ python tools/validate_expected_lineage.py
expected lineage answer key is structurally valid
$ python analysis/verify_lineage_self_check.py
PASS: 4 hops and 1 source node(s) for TERADATA_DW.LOAN_PORTFOLIO_MART.INTEREST_RATE resolve to real artifacts; answer key unchanged
```
