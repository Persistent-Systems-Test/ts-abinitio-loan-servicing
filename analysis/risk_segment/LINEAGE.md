# Lineage: `TERADATA_DW.LOAN_PORTFOLIO_MART.RISK_SEGMENT`

`TERADATA_DW.LOAN_PORTFOLIO_MART.RISK_SEGMENT` is a direct pass-through / dimension carry-forward from the Oracle `BORROWER.RISK_SEGMENT` source column. It is not computed: there is no formula, aggregation, or conditional logic in this lineage. The path contains three column-level hops, with a single source column, `BORROWER.RISK_SEGMENT`.

## Source-to-target story

The Oracle `BORROWER.RISK_SEGMENT` column is read by `enrich_dimensions` through the `borrower_input` `INPUT_TABLE` component. The borrower record is joined onto the balance record on `borrower_id` through `xfr/enrich_dimensions.xfr`; the result is materialized to the enriched file using the mart-shaped record format. `load_loan_portfolio_mart` then reads that enriched file and upserts the value into the Teradata mart through `xfr/load_loan_portfolio_mart.xfr`. Unlike the marquee `OUTSTANDING_LOAN_BALANCE`, which is computed from principal, payments, interest, and write-offs, `RISK_SEGMENT` is simply carried forward from the borrower dimension.

## Table-level dependency inventory

| From | To | Via graph | Component |
|---|---|---|---|
| `ORACLE_LOAN_SERVICING.BORROWER` | `loan_enriched` (file, `dml/loan_portfolio_mart.dml`) | `enrich_dimensions` | `borrower_input -> enrich_join -> enriched_output` |
| `loan_enriched` (file, `dml/loan_portfolio_mart.dml`) | `TERADATA_DW.LOAN_PORTFOLIO_MART` | `load_loan_portfolio_mart` | `enriched_input -> mart_output` |

## Column-level mapping table

| Hop | Graph (`.mp`) | Component | Transform/SQL file | Exact expression | Input → Output | Record format |
|---:|---|---|---|---|---|---|
| 1 | `graphs/enrich_dimensions.mp` | `borrower_input (INPUT_TABLE)` | `sql/oracle/extract_borrower.sql` | `SELECT BORROWER_ID, BORROWER_NAME, POSTAL_CODE, RISK_SEGMENT, BORROWER_SINCE FROM BORROWER` | `ORACLE_LOAN_SERVICING.BORROWER.RISK_SEGMENT` → `borrower.risk_segment` | `dml/borrower.dml` |
| 2 | `graphs/enrich_dimensions.mp` | `enrich_join (JOIN)` | `xfr/enrich_dimensions.xfr` (line 13) | `out.risk_segment :: borrower.risk_segment;` | `borrower.risk_segment` → `loan_portfolio_mart.risk_segment` | `dml/loan_portfolio_mart.dml` |
| 3 | `graphs/load_loan_portfolio_mart.mp` | `mart_output (OUTPUT_TABLE, TERADATA_DW)` | `xfr/load_loan_portfolio_mart.xfr` (line 5) | `out.risk_segment :: in.risk_segment;` | `loan_portfolio_mart.risk_segment` (from `$ENRICHED_LOAN_PATH` file) → `TERADATA_DW.LOAN_PORTFOLIO_MART.RISK_SEGMENT` | `dml/loan_portfolio_mart.dml` |

Hop 2 uses the join keys `loan_id, borrower_id, product_id, branch_id`; the relevant key for this attribute is `borrower_id` (`balance.borrower_id = borrower.borrower_id`). Hop 3 uses an `UPSERT` keyed by `LOAN_ID`.

## Node classification

### Source columns

- `BORROWER.RISK_SEGMENT` — the sole physical source column, selected from the Oracle `BORROWER` table.

### Intermediate fields

- `borrower.risk_segment` — the field read from the borrower input record.
- `loan_portfolio_mart.risk_segment` — the field in the enriched file's mart-shaped record.

### Runtime parameters

The following PSET values are runtime metadata, not source columns:

- `psets/enrich_dimensions.pset`: `ENVIRONMENT`, `AS_OF_DATE`, `BALANCE_CALC_PATH`, `ENRICHED_LOAN_PATH`, `TERADATA_REFERENCE_CONNECTION`, `GRAPH_NAME`.
- `psets/load_loan_portfolio_mart.pset`: `ENVIRONMENT`, `AS_OF_DATE`, `ENRICHED_LOAN_PATH`, `TERADATA_CONNECTION`, `TARGET_TABLE`, `GRAPH_NAME`, `LOAD_MODE`.

### Derived fields

None. `RISK_SEGMENT` has no derived field, formula, aggregation, or conditional expression in its path.

## Lineage flow

```mermaid
flowchart LR
    source["ORACLE BORROWER.RISK_SEGMENT"] -->|"SELECT ... RISK_SEGMENT ... FROM BORROWER"| borrower["enrich_dimensions.borrower_input"]
    borrower -->|"borrower_id: balance.borrower_id = borrower.borrower_id"| join["enrich_join (xfr/enrich_dimensions.xfr)"]
    join -->|"out.risk_segment :: borrower.risk_segment;"| enriched["enriched file (dml/loan_portfolio_mart.dml)"]
    enriched -->|"out.risk_segment :: in.risk_segment;"| load["load_loan_portfolio_mart.mart_output (xfr/load_loan_portfolio_mart.xfr)"]
    load -->|"UPSERT by LOAN_ID"| target["TERADATA_DW.LOAN_PORTFOLIO_MART.RISK_SEGMENT"]
```

## Cited artifacts

- `graphs/enrich_dimensions.mp`
- `graphs/load_loan_portfolio_mart.mp`
- `graphs/extract_loan_accounts.mp`
- `xfr/enrich_dimensions.xfr`
- `xfr/load_loan_portfolio_mart.xfr`
- `xfr/extract_loan_accounts.xfr`
- `dml/borrower.dml`
- `dml/loan_portfolio_mart.dml`
- `dml/loan_balance_calc.dml`
- `dml/loan_account_snapshot.dml`
- `sql/oracle/extract_borrower.sql`
- `sql/oracle/extract_loan_accounts.sql`
- `sql/oracle/loan_servicing_schema.sql`
- `sql/teradata/reference_and_mart.sql`
- `psets/enrich_dimensions.pset`
- `psets/load_loan_portfolio_mart.pset`
- `scheduler/loan_servicing.jil`

## Unresolved / ambiguous / side-branch findings

- **Dead-selected-column:** `extract_loan_accounts.mp` selects `b.RISK_SEGMENT` on line 15 through a `BORROWER` join, but `xfr/extract_loan_accounts.xfr` has no `out.risk_segment` mapping and `dml/loan_account_snapshot.dml` has no `risk_segment` field. The selected column is dropped and does not flow to the mart through the account-snapshot/balance branch. The authoritative source is therefore the separate `BORROWER` lookup in `enrich_dimensions` through `borrower_input`.
- **Duplicate borrower read:** `BORROWER` is read twice: once by `extract_loan_accounts.mp`, where `RISK_SEGMENT` is discarded, and once by `enrich_dimensions.mp`, where it is carried. Only the `enrich_dimensions` read contributes to this attribute's lineage.
- **Extract record-format mismatch:** In `extract_loan_accounts.mp`, the `INPUT_TABLE` declares `record_format = dml/loan_account_snapshot.dml`, while the `REFORMAT` declares `input_record_format = dml/loan_account.dml`. This estate-level record-format inconsistency is adjacent to, but not on, the authoritative `RISK_SEGMENT` path. It does not affect this lineage.
- **Embedded versus companion SQL reconciled:** The borrower input's embedded SQL in `enrich_dimensions.mp` and companion `sql/oracle/extract_borrower.sql` select the identical column set: `BORROWER_ID, BORROWER_NAME, POSTAL_CODE, RISK_SEGMENT, BORROWER_SINCE`. No discrepancy was found.
- **Join-key specification breadth:** `enrich_join` lists four keys (`loan_id, borrower_id, product_id, branch_id`) across four heterogeneous inputs. The borrower record contains only `borrower_id`, so `RISK_SEGMENT` joins meaningfully on `borrower_id` (`balance.borrower_id = borrower.borrower_id`).

## Non-impacts

- `LOAN_ACCOUNT.*` (principal, interest rate, dates), `PAYMENT_TXN.*` (principal, interest, write-off), and the outstanding-balance computation do not feed `RISK_SEGMENT`.
- `PRODUCT_DIM`, `BRANCH_DIM`, `RATE_INDEX`, `POSTAL_CODE`, and `BORROWER_SINCE` do not feed `RISK_SEGMENT`.

## Verification

From the repository root, `python tools/validate_expected_lineage.py` produced:

```text
expected lineage answer key is structurally valid
```

The validator exited with code 0. The `OUTSTANDING_LOAN_BALANCE` answer key's node and hop checks do not directly apply to `RISK_SEGMENT`, because it targets a different mart attribute. Structural verification for this analysis confirms that all cited paths resolve on disk and that every hop is backed by a quoted SQL or transform expression. The final two hops share the `enrich_dimensions` and `load_loan_portfolio_mart` graphs and transforms with the `OUTSTANDING_LOAN_BALANCE` answer-key path, confirming the shared pipeline tail.
