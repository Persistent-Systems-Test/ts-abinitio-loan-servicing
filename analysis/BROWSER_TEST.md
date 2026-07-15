# GATE 2 — Browser verification of `lineage_viz.html`

**Result: PASS.**

The interactive lineage graph was opened directly from
`file:///home/ubuntu/repos/ts-abinitio-loan-servicing/analysis/lineage_viz.html`
(no server, no network dependency; JSON is inlined). Every source node and every
hop of the `OUTSTANDING_LOAN_BALANCE` chain was clicked in order and each detail
panel was compared against `analysis/LINEAGE.json` and
`expected/outstanding_loan_balance_lineage.json`.

## Screen recording (mandatory)

A real, continuous screen recording of the live click-through:

- `analysis/browser_test/lineage_viz_clickthrough.mp4`

This is a genuine capture of the on-screen session (not a screenshot montage and
not a headless capture).

## What was clicked / verified

| # | Clicked | Panel showed | Matches evidence? |
|---|---|---|---|
| 1 | Source `[S] LOAN_ACCOUNT.ORIGINAL_PRINCIPAL` | graph `extract_loan_accounts`, `xfr/extract_loan_accounts.xfr`, stage `loan_account_snapshot.original_principal` | yes |
| 2 | Source `[S] PAYMENT_TXN.PRINCIPAL_COMPONENT` | graph `extract_payments`, `xfr/extract_payments.xfr`, stage `payment_txn.principal_component`, plus proposed-rename note | yes |
| 3 | Derived `[fx] rollup.cumulative_principal_paid` | graph `rollup_payments`, rule `init :: in.principal_component; accumulate :: out + in.principal_component (SUM by loan_id)` | yes |
| 4 | Derived `[fx] balance_calc.accrued_interest` | `round(acct.original_principal * acct.annual_interest_rate * (days_between(origination_date, snapshot_date)/365.0), 2)` | yes |
| 5 | Derived `[fx] balance_calc.outstanding_loan_balance` | `round(out.original_principal - out.cumulative_principal_paid + out.accrued_interest - out.written_off_amount, 2)` | yes |
| 6 | Target `[T] LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` | graph `load_loan_portfolio_mart`, hop `load (UPSERT)` on `LOAN_ID` | yes |
| 7 | Edge `balance_calc.outstanding_loan_balance → mart.outstanding_loan_balance (staging)` | hop `carry-forward`, graph `enrich_dimensions`, `xfr/enrich_dimensions.xfr` | yes |

Nodes are distinguished by **shape + text tag** (ellipse `[S]`, rectangle `[I]`,
dashed rounded `[fx]`, thick border `[T]`), so the graph is readable without
relying on color. Wide chain scrolls horizontally to reach the enrich/load
stages (verified in the recording).

## Screenshots (ordered evidence)

1. `browser_test/01_original_principal.png`
2. `browser_test/02_principal_component.png`
3. `browser_test/03_rollup_cumulative.png`
4. `browser_test/04_accrued_interest.png`
5. `browser_test/05_outstanding_balance.png`
6. `browser_test/06_mart_target.png`
7. `browser_test/07_carry_forward_edge.png`

## Defects found / fixed

None. The visualization rendered and behaved correctly on the first pass; no
re-record was required.
