# Impact analysis — add `LOAN_PORTFOLIO_MART.INTEREST_RATE`

## Change definition

Add `INTEREST_RATE DECIMAL(7,5)` to `TERADATA_DW.LOAN_PORTFOLIO_MART`, populated
from Oracle `LOAN_ACCOUNT.ANNUAL_INTEREST_RATE` and positioned immediately after
`OUTSTANDING_LOAN_BALANCE` so analysts read the rate next to the balance.

This is **additive and value-preserving**: no existing column changes name, type,
position relative to its neighbours before it, or value. The rate is copied
without arithmetic, so the mart value equals the OLTP value at
`SNAPSHOT_DATE = :BATCH_DATE`.

## Direct impacts

| # | Artifact | Change | Status |
|---|---|---|---|
| 1 | `sql/teradata/reference_and_mart.sql` | new `INTEREST_RATE DECIMAL(7,5)` column in `LOAN_PORTFOLIO_MART` | done |
| 2 | `dml/loan_portfolio_mart.dml` | new `decimal("7.5") interest_rate;` field, ordered to match the DDL | done |
| 3 | `xfr/load_loan_portfolio_mart.xfr` | new mapping `out.interest_rate :: in.interest_rate;` | done |
| 4 | `graphs/load_loan_portfolio_mart.mp` | embedded `INSERT` column list and `VALUES` list extended with `INTEREST_RATE` / `:INTEREST_RATE` | done |
| 5 | `dml/loan_balance_calc.dml` | new `decimal("7.5") annual_interest_rate;` field so the compute stage can carry the rate | done |
| 6 | `xfr/compute_outstanding_balance.xfr` | new mapping `out.annual_interest_rate :: acct.annual_interest_rate;` | done |
| 7 | `xfr/enrich_dimensions.xfr` | new mapping `out.interest_rate :: balance.annual_interest_rate;` (stage-field rename) | done |
| 8 | `README.md` | documents the new mart column and its chain | done |

**Not** impacted, although a naive change would touch them:

- `sql/oracle/loan_servicing_schema.sql` — `ANNUAL_INTEREST_RATE NUMBER(7,5) NOT NULL` already exists.
- `sql/oracle/extract_loan_accounts.sql` and the embedded `SELECT` in
  `graphs/extract_loan_accounts.mp` — both already select `la.ANNUAL_INTEREST_RATE`.
- `xfr/extract_loan_accounts.xfr`, `dml/loan_account.dml`,
  `dml/loan_account_snapshot.dml` — the rate is already mapped and already staged.

Because a physical target table gains a column, deployment needs
`ALTER TABLE LOAN_PORTFOLIO_MART ADD INTEREST_RATE DECIMAL(7,5);` before the first
load with the new record layout, and any Teradata load utility definition
generated from the old layout must be regenerated.

## Downstream impacts

Traced hop by hop from the changed artifacts:

1. `loan_balance_calc` record width grows by one field — every reader of that
   staging file must use the updated DML. The only reader is `enrich_dimensions`
   (`graphs/enrich_dimensions.mp`, `balance_input`), which is updated.
2. `loan_portfolio_mart` record width grows by one field — its only reader is
   `load_loan_portfolio_mart` (`enriched_input`), which is updated. Any staged
   file written by a previous run has the old layout and is **not** readable by
   the new graph; re-run `enrich_dimensions` for the day being reloaded rather
   than loading a stale enriched file.
3. `LOAN_PORTFOLIO_MART` gains `INTEREST_RATE`. `SELECT *` consumers see a new
   column; positional consumers (`INSERT ... SELECT *`, BTEQ exports, fixed-width
   extracts) break unless they are regenerated, because the new column sits
   between `OUTSTANDING_LOAN_BALANCE` and `BALANCE_AS_OF_DATE`. Appending at the
   end of the table would avoid that at the cost of the requested column
   adjacency; the adjacency was requested, so positional consumers must be
   reviewed.
4. Dashboard/reporting layers can now display the rate; rows loaded before the
   change carry `NULL` until each `LOAN_ID`'s next UPSERT, so a backfill run over
   the desired history is required for a complete column.
5. Lineage and impact documentation for the mart (`analysis/LINEAGE.json`,
   `analysis/LINEAGE.md`, `analysis/BUSINESS_DOCUMENTATION.md`,
   `analysis/lineage_viz.html`) is regenerated in this change.

## Non-impacts

- `OUTSTANDING_LOAN_BALANCE` and every field feeding it are untouched. The
  accrued-interest expression still reads `acct.annual_interest_rate`; adding a
  second consumer of that alias changes no value. `expected/outstanding_loan_balance_lineage.json`
  therefore remains accurate and was not edited.
- The payment path (`extract_payments`, `rollup_payments`, `dml/payment_txn.dml`,
  `dml/payment_rollup.dml`) is untouched.
- Borrower, product and branch enrichment inputs are untouched;
  `PRODUCT_DIM.DEFAULT_INTEREST_RATE` is deliberately **not** the source of the
  new column and keeps its existing role.
- `cdc_loan_balances` is untouched: it already carried `annual_interest_rate` and
  its output feeds no downstream graph.
- Orchestration is untouched — no new job, no new dependency:
  `scheduler/loan_servicing.jil`, `scripts/*.ksh` and every `psets/*.pset` are
  unchanged. The `BALANCE_FORMULA` PSET value still matches the balance
  expression.
- `LOAN_DISBURSEMENT` / `RATE_INDEX` paths are unrelated.

## Recommended validation

1. `python tools/validate_expected_lineage.py` — answer key still structurally valid.
2. `python analysis/verify_lineage_self_check.py` — every hop of the new chain
   resolves to a real artifact; answer key unmodified.
3. Field-count parity check: `dml/loan_portfolio_mart.dml` (16 fields) against the
   `LOAN_PORTFOLIO_MART` DDL (16 columns) and against both lists of the embedded
   `INSERT` (16 targets, 16 binds), in identical order.
4. Field-count parity check: `dml/loan_balance_calc.dml` against the outputs
   assigned in `xfr/compute_outstanding_balance.xfr`.
5. In a non-production sandbox: `ALTER TABLE` the mart, re-run
   `scripts/run_loan_balance_flow.ksh` for one `AS_OF_DATE`, then assert
   `INTEREST_RATE` equals `LOAN_ACCOUNT.ANNUAL_INTEREST_RATE` for the same
   `LOAN_ID`/`SNAPSHOT_DATE`, that it is non-null for every loaded row, and that
   `OUTSTANDING_LOAN_BALANCE` is bit-for-bit unchanged versus the prior run.
6. Review positional mart consumers (`SELECT *`, exports) for the inserted column.

## Cross-check against the answer key

`expected/impact_analysis_example.md` is the answer key for a **different**
change: renaming `PAYMENT_TXN.PRINCIPAL_COMPONENT`. It therefore does not apply
here and no agreement/deviation diff is possible for the change itself. Two of
its statements are still worth reconciling:

- It lists the "interest-rate … path" among the non-impacts of that rename. That
  remains true after this change: the rename touches the principal path only, and
  the new column depends solely on `LOAN_ACCOUNT.ANNUAL_INTEREST_RATE`.
- Its structure (direct impacts → downstream → non-impacts) is followed above.
  Note the asymmetry: a rename is value-invariant but touches source DDL and
  extraction SQL, whereas this addition needs **no** source-side change and is
  value-invariant for all pre-existing columns.

If that rename were later applied on top of this change, the impact set would be
unchanged from the answer key — `INTEREST_RATE` does not depend on
`PRINCIPAL_COMPONENT`.
