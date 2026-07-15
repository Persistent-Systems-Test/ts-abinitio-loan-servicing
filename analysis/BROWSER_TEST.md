# GATE 2 — Browser verification of `lineage_viz.html`

**Result: PASS**

The interactive lineage visualization (`analysis/lineage_viz.html`) was opened in a
real Chrome session on the desktop and driven through a full click-through while a
genuine screen recording captured the on-screen interaction. Every source-column
node, every intermediate/derived/target node, and a directed edge were clicked, and
each resulting detail panel was checked against `analysis/LINEAGE.json` and
`expected/outstanding_loan_balance_lineage.json`.

- Recording: `analysis/browser_test/gate2_lineage_viz_clickthrough.mp4`
- Screenshots: `analysis/browser_test/01..09_*.png`
- URL under test: `file:///home/ubuntu/repos/ts-abinitio-loan-servicing/analysis/lineage_viz.html`

## What was clicked and verified

### Source column nodes (all 7)

| # | Source column clicked | Detail panel (graph / stage column / rule) | Matches LINEAGE.json + answer key |
|---|---|---|---|
| 1 | `LOAN_ACCOUNT.ORIGINAL_PRINCIPAL` | extract_loan_accounts / loan_account_snapshot.original_principal / `out.original_principal :: in.original_principal` | Yes |
| 2 | `LOAN_ACCOUNT.ANNUAL_INTEREST_RATE` | extract_loan_accounts / loan_account_snapshot.annual_interest_rate / `out.annual_interest_rate :: in.annual_interest_rate` | Yes |
| 3 | `LOAN_ACCOUNT.ORIGINATION_DATE` | extract_loan_accounts / loan_account_snapshot.origination_date / `out.origination_date :: in.origination_date` | Yes |
| 4 | `LOAN_ACCOUNT.SNAPSHOT_DATE` | extract_loan_accounts / loan_account_snapshot.snapshot_date / `out.snapshot_date :: in.snapshot_date` | Yes |
| 5 | `PAYMENT_TXN.PAYMENT_DATE` | extract_payments / payment_txn.payment_date / `out.payment_date :: in.payment_date` | Yes |
| 6 | `PAYMENT_TXN.PRINCIPAL_COMPONENT` | extract_payments / payment_txn.principal_component / `out.principal_component :: in.principal_component` | Yes |
| 7 | `PAYMENT_TXN.WRITTEN_OFF_AMOUNT` | extract_payments / payment_txn.written_off_amount / `if (in.payment_status == "POSTED") in.written_off_amount else 0` | Yes |

### Intermediate / derived / target hops

| Node clicked | Detail panel (graph / rule) | Matches |
|---|---|---|
| `payment_rollup.cumulative_principal_paid` | rollup_payments / init + accumulate sum grouped by loan_id | Yes |
| `payment_rollup.written_off_amount` | rollup_payments / sum grouped by loan_id | Yes |
| `loan_balance_calc.original_principal` / `.cumulative_principal_paid` / `.written_off_amount` | compute_outstanding_balance / carry-forward from join ports | Yes |
| `loan_balance_calc.accrued_interest` `[fx]` | compute_outstanding_balance / `round(acct.original_principal * acct.annual_interest_rate * (days_between(acct.origination_date, acct.snapshot_date) / 365.0), 2)` | Yes |
| `loan_balance_calc.outstanding_loan_balance` `[fx]` | compute_outstanding_balance / `round(out.original_principal - out.cumulative_principal_paid + out.accrued_interest - out.written_off_amount, 2)` | Yes |
| `loan_portfolio_mart.outstanding_loan_balance` `[fx]` | enrich_dimensions / `out.outstanding_loan_balance :: balance.outstanding_loan_balance` (loan_balance_calc JOIN port) | Yes |
| `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` `[T]` | load_loan_portfolio_mart / `out.outstanding_loan_balance :: in.outstanding_loan_balance; UPSERT INTO LOAN_PORTFOLIO_MART key LOAN_ID` | Yes |

### Directed edge

Clicking the `LOAN_ACCOUNT.ORIGINAL_PRINCIPAL → loan_account_snapshot.original_principal`
edge renders the directed `from → to` hop with graph, XFR transform, stage column, and
rule — confirming edge clicks work in addition to node clicks.

## Defect found and fixed

During the first pass, four source-column nodes
(`LOAN_ACCOUNT.ANNUAL_INTEREST_RATE`, `LOAN_ACCOUNT.ORIGINATION_DATE`,
`LOAN_ACCOUNT.SNAPSHOT_DATE`, `PAYMENT_TXN.PAYMENT_DATE`) rendered as **dangling boxes**
— they had no outgoing edge and clicking them showed only the generic "Source column
node" placeholder. Root cause: neither the viz `edges` array nor
`LINEAGE.json.outstanding_loan_balance_lineage.column_edges` contained the extract-stage
edges mapping those source columns to their normalized stage columns.

Fix (applied to both `LINEAGE.json` and the inline JSON in `lineage_viz.html`, sourced
from the actual XFRs): added the four extract-stage direct-map edges, plus a
`payment_txn.payment_date → payment_rollup.cumulative_principal_paid` ordering-key edge
so `payment_date`'s true role (rollup sort / as-of ordering, not the summed value) is
shown. After the fix all 7 source nodes connect through to the target with correct
detail panels, and both Gate 1 validators still pass.

An earlier separate defect (SVG `rect` used attribute `w` instead of `width`, so node
boxes did not render) was fixed before this recording.

## Gate 1 (re-run after the fix)

```text
$ python tools/validate_expected_lineage.py
expected lineage answer key is structurally valid

$ python analysis/verify_against_answer_key.py
PASS: canonical LINEAGE.json covers all 7 answer-key source nodes and all 6 answer-key hops
```

## Evidence

Graph loaded (all nodes render, distinct shapes/tags):

![graph loaded](browser_test/01_graph_loaded.png)

Source node — `ANNUAL_INTEREST_RATE` now connected (previously dangling):

![annual interest rate](browser_test/02_source_annual_interest_rate.png)

Source node — `PRINCIPAL_COMPONENT` (the rename target):

![principal component](browser_test/03_source_principal_component.png)

Source node — `WRITTEN_OFF_AMOUNT` (conditional map):

![written off amount](browser_test/04_source_written_off_amount.png)

Hop — rollup `cumulative_principal_paid`:

![rollup](browser_test/05_hop_rollup_cumulative.png)

Hop — `accrued_interest` day-count formula:

![accrued interest](browser_test/06_hop_accrued_interest.png)

Hop — `outstanding_loan_balance` formula:

![outstanding balance](browser_test/07_hop_outstanding_balance.png)

Target — load UPSERT into `LOAN_PORTFOLIO_MART`:

![target load](browser_test/08_target_load_upsert.png)

Directed edge click:

![edge click](browser_test/09_edge_click.png)
