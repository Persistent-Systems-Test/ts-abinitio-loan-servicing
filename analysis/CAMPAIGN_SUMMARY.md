# Five-Attribute Lineage Campaign Summary

## Campaign scope & coverage

This campaign consolidates five namespaced static lineage analyses generated
from the checked-in Ab Initio graph exports, XFR transforms, DML layouts,
embedded and companion SQL, PSET metadata, and orchestration files. No live
database, Ab Initio runtime, `air` command, shell wrapper, or scheduler was
used.

| Attribute | Source columns | Hop count | Derivation type | Deliverables | Verification |
|---|---|---:|---|---|---|
| `TERADATA_DW.LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` | 7 source nodes: four `LOAN_ACCOUNT` fields (`ORIGINAL_PRINCIPAL`, `ANNUAL_INTEREST_RATE`, `ORIGINATION_DATE`, `SNAPSHOT_DATE`) plus `PAYMENT_TXN.PRINCIPAL_COMPONENT`, `PAYMENT_DATE`, and `WRITTEN_OFF_AMOUNT` | 6 major hops | Arithmetic balance derivation plus payment aggregation, carry-forward, and UPSERT load | `analysis/outstanding_loan_balance/LINEAGE.json`; `analysis/outstanding_loan_balance/LINEAGE.md` | Answer-key comparison: **7/7 source nodes and 6/6 hops matched**; `python tools/validate_expected_lineage.py` passed |
| `TERADATA_DW.LOAN_PORTFOLIO_MART.ACCRUED_INTEREST` | `LOAN_ACCOUNT.ORIGINAL_PRINCIPAL`, `ANNUAL_INTEREST_RATE`, `ORIGINATION_DATE`, `SNAPSHOT_DATE` | 7 detailed hops | Arithmetic derivation on a 365-day basis, then carry-forward and UPSERT | `analysis/accrued_interest/LINEAGE.json`; `analysis/accrued_interest/LINEAGE.md` | Structural self-check; validator passed; shared source and accrued-interest hop agree with the OLB answer key |
| `TERADATA_DW.LOAN_PORTFOLIO_MART.CUMULATIVE_PRINCIPAL_PAID` | Value source `PAYMENT_TXN.PRINCIPAL_COMPONENT`; `PAYMENT_TXN.LOAN_ID` is a grouping/join-key dependency | 5 | Aggregation (ROLLUP SUM by `LOAN_ID`), carry-forward, and UPSERT | `analysis/cumulative_principal_paid/LINEAGE.json`; `analysis/cumulative_principal_paid/LINEAGE.md` | Structural self-check; validator passed; source and rollup sub-chain agree with OLB and the answer key |
| `TERADATA_DW.LOAN_PORTFOLIO_MART.BRANCH_REGION` | Value source `TERADATA_REFERENCE.BRANCH_DIM.BRANCH_REGION`; `LOAN_ACCOUNT.BRANCH_ID` supplies the row-selection join key | 2 value hops, plus a 3-step join-key dependency trace | Dimension direct-map/carry-forward and UPSERT | `analysis/branch_region/LINEAGE.json`; `analysis/branch_region/LINEAGE.md` | Structural self-check; validator passed; shared enrichment/load terminal structure agrees with OLB |
| `TERADATA_DW.LOAN_PORTFOLIO_MART.RISK_SEGMENT` | Single value source `ORACLE_LOAN_SERVICING.BORROWER.RISK_SEGMENT`; `BORROWER_ID` selects the borrower row | 3 | Dimension direct read, enrichment carry-forward, and UPSERT | `analysis/risk_segment/LINEAGE.json`; `analysis/risk_segment/LINEAGE.md` | Structural self-check; validator passed; shared enrichment/load terminal structure agrees with the other children |

The pre-existing campaign deliverables remain in place:

- `analysis/LINEAGE.json`
- `analysis/LINEAGE.md`
- `analysis/IMPACT_ANALYSIS.md`
- `analysis/BUSINESS_DOCUMENTATION.md`

The namespaced child files are copies of the eight supplied attachment files;
each JSON file parses successfully.

## Consistency & differences across children

### Agreements on shared sub-chains

1. **Account extraction is consistent.** All relevant children use
   `extract_loan_accounts` and `xfr/extract_loan_accounts.xfr` to map the
   account fields into `loan_account_snapshot.*`.
2. **Payment principal aggregation is consistent.** The OLB and cumulative
   principal analyses agree on:

   ```text
   PAYMENT_TXN.PRINCIPAL_COMPONENT
   -> payment_txn.principal_component
   -> payment_rollup.cumulative_principal_paid
   ```

   The rollup is keyed by `loan_id` and uses initialization plus accumulation
   in `xfr/rollup_payments.xfr`.
3. **Accrued-interest derivation is consistent.** The OLB and accrued-interest
   analyses agree that only the account alias (`acct.*`) contributes to the
   accrued-interest expression:

   ```text
   round(
       acct.original_principal
       * acct.annual_interest_rate
       * (days_between(acct.origination_date, acct.snapshot_date) / 365.0),
       2
   )
   ```

   The payment alias (`payments.*`) is attached by the compute JOIN but does
   not contribute to `ACCRUED_INTEREST`.
4. **Shared compute carry-forward is consistent.** Both payment and balance
   analyses resolve `payments` to the right input port of
   `join_account_payments` and `acct` to the left input port. Both identify
   `loan_balance_calc.*` as the compute-stage record.
5. **Shared enrichment and load are consistent.** All applicable children
   agree on the terminal sequence:

   ```text
   loan_balance_calc.* 
   -> enrich_dimensions / xfr/enrich_dimensions.xfr
   -> loan_portfolio_mart.*
   -> load_loan_portfolio_mart / xfr/load_loan_portfolio_mart.xfr
   -> LOAN_PORTFOLIO_MART.*
   ```

   The load is an `UPSERT` keyed by `LOAN_ID`.
6. **Branch-region semantics are distinct and consistent.** The value comes
   from `TERADATA_REFERENCE.BRANCH_DIM.BRANCH_REGION`, not from Oracle loan
   account data. `LOAN_ACCOUNT.BRANCH_ID` selects the matching reference row;
   it is a dependency for row selection, not the value source.
7. **Risk-segment semantics are distinct and consistent.** The value comes
   from `ORACLE_LOAN_SERVICING.BORROWER.RISK_SEGMENT` through the
   `borrower_input` port of `enrich_dimensions`. The exact enrichment
   assignment is `out.risk_segment :: borrower.risk_segment;`, followed by
   the standard mart-load mapping. It is a direct dimension carry-forward
   with no arithmetic, aggregation, or conditional logic.
8. **The risk-segment child confirms the shared enrichment/load tail.** Its
   three hops are the borrower source read, the `enrich_dimensions` carry,
   and the `load_loan_portfolio_mart` UPSERT. This is consistent with the
   enrichment hops in the other children.
9. **The CDC branch is consistently excluded.** All children that mention
   orchestration identify `cdc_loan_balances` as an unconsumed side branch,
   not a data-lineage predecessor of the target attributes.

### Differences in granularity or notation

- The child OLB deliverable represents the answer-key-compatible **6 major
  hops**, while the prior root `analysis/LINEAGE.json` represented the same
  chain as **17 explicit hops**, including each extraction map, rollup field,
  join-alias carry-forward, formula input, enrichment map, and load map. This
  is a granularity difference, not a lineage disagreement.
- The accrued-interest child represents its four extraction maps, one formula
  hop, enrichment carry, and load as 7 hops. The OLB child groups the four
  source maps into its source-node inventory and then reports the six major
  target hops.
- The cumulative-principal child includes `PAYMENT_TXN.LOAN_ID` as a
  grouping/join-key dependency. The OLB answer-key source inventory also
  includes `PAYMENT_TXN.PAYMENT_DATE` as a rollup-support node. These are
  supporting dependencies and do not change the principal-value lineage.
- Formula notation varies between normalized answer-key wording and exact XFR
  expressions with `acct.*`, `payments.*`, `out.*`, and `round(..., 2)`.
  The underlying formulas and inputs agree.
- The branch-region child includes a separate join-key trace through
  `LOAN_ACCOUNT.BRANCH_ID` and `loan_balance_calc.branch_id`; the value chain
  itself remains the requested two-hop dimension carry-forward.

**Actual disagreements:** none found. Differences are limited to scope,
granularity, support-key inclusion, and notation.

## Unresolved references and findings

The following list is deduplicated across all five child deliverables, the
prior root lineage analysis, and the static inventory. Findings are retained
rather than silently corrected.

### Record-format and field-layout findings

1. **Account INPUT_TABLE/reformat DML mismatch.**
   `graphs/extract_loan_accounts.mp` labels the INPUT_TABLE with
   `dml/loan_account_snapshot.dml`, while
   `reformat_account_snapshot.input_record_format` is
   `dml/loan_account.dml`. The XFR `in.*` fields match the source-shaped
   `loan_account.dml`; this is the effective input used for lineage, but the
   graph metadata remains inconsistent.
2. **Account date-format mismatch.**
   `dml/loan_account.dml` declares `origination_date` as
   `date("YYYY-MM-DD")` and `snapshot_date` as `date("\n")`, while
   `dml/loan_account_snapshot.dml` uses comma delimiters for both. This is
   relevant to the `days_between` accrued-interest calculation; runtime parsing
   was not available to resolve the inconsistency.
3. **Product reference DML label mismatch.**
   The branch-region child notes that `product_reference` declares
   `dml/loan_product.dml`, while no `dml/product_dim.dml` exists. This is on
   the product enrichment branch and does not affect `BRANCH_REGION`.
4. **Payment DML reuse.**
   `extract_payments` uses `dml/payment_txn.dml` for the input, reformat input
   and output, and staging output. The field set is consistent, so this is
   informational rather than a broken reference.

### SQL and graph findings

5. **Dropped account-extraction SQL columns.**
   `extract_loan_accounts` SQL selects borrower/product descriptive columns
   that `xfr/extract_loan_accounts.xfr` does not emit. They are not lineage
   inputs to the account-derived target fields; borrower, product, and branch
   values are re-sourced in `enrich_dimensions`.
6. **Dropped `RISK_SEGMENT` in the account-extraction branch.**
   `extract_loan_accounts.mp` selects `b.RISK_SEGMENT` through its
   `BORROWER` join, but `xfr/extract_loan_accounts.xfr` has no
   `out.risk_segment` assignment and `dml/loan_account_snapshot.dml` has no
   `risk_segment` field. The selected value is dropped; the authoritative
   lineage is the separate `borrower_input` read in `enrich_dimensions`.
7. **Duplicate borrower read.**
   `BORROWER` is read in both `extract_loan_accounts` (where `RISK_SEGMENT` is
   discarded) and `enrich_dimensions` (where it is carried). Only the latter
   contributes to the target `RISK_SEGMENT` lineage.
8. **Missing `sql_file` for the mart load.**
   `load_loan_portfolio_mart.mp` contains an embedded INSERT but has no
   `sql_file` property. The INSERT was reconciled against
   `sql/teradata/reference_and_mart.sql` and
   `xfr/load_loan_portfolio_mart.xfr`; this is a documentation/reference gap,
   not a missing load target.
9. **CDC XFR field mismatch.**
   `xfr/cdc_loan_balances.xfr` references `old.as_of_date` and
   `new.as_of_date`, but `dml/loan_account_snapshot.dml` contains
   `snapshot_date` and no `as_of_date`.
10. **CDC output is not consumed.**
   `cdc_loan_balances` is a scheduling side branch. Its output is not read by
   `compute_outstanding_balance`, which reads the account snapshot staging path.
11. **Positional JOIN alias binding.**
   `compute_outstanding_balance.xfr` uses `acct.*` and `payments.*`, while the
   JOIN declares left and right ports rather than explicit alias names. The
   analyses resolve `acct` to the left account-snapshot port and `payments` to
   the right payment-rollup port by position.
12. **Broad enrichment key specification for RISK_SEGMENT.**
    `enrich_join` lists `loan_id`, `borrower_id`, `product_id`, and `branch_id`
    across heterogeneous inputs. For the risk-segment value, the meaningful
    key is `borrower_id` (`balance.borrower_id = borrower.borrower_id`); the
    other listed keys do not come from the borrower record.
13. **Reference dimension source boundary.**
   No graph in this estate loads `BRANCH_DIM`; `BRANCH_REGION` lineage
   terminates at the assumed pre-loaded reference table.
14. **Filter-only effective date.**
   `BRANCH_DIM.EFFECTIVE_DATE` controls the `<= :AS_OF_DATE` filter but is not
   projected or mapped to a mart value. It is a selection dependency only.
15. **Rate scale is an artifact assumption.**
   `annual_interest_rate` is represented as `decimal(7.5)` and used directly
    in the arithmetic. No runtime values were available to confirm its unit
    convention.

### Repository/path and inventory findings

16. **JIL absolute-path prefix mismatch.**
    `scheduler/loan_servicing.jil` references literal paths rooted at
    `/data/projects/loan_servicing`, while this checkout is under
    `/home/ubuntu/repos/ts-abinitio-loan-servicing`. The corresponding
    repository-relative graphs, PSETs, and scripts exist; the literal JIL
    paths do not resolve in this checkout.
17. **Artifacts not referenced by any graph/script.**
    The static inventory identified:

    - `dml/loan_disbursement.dml`
    - `sql/oracle/extract_disbursements.sql`
    - `sql/oracle/loan_servicing_schema.sql`
    - `sql/teradata/reference_and_mart.sql`
    - `scheduler/loan_servicing.jil` (the scheduler source itself)
    - `scripts/run_loan_balance_flow.ksh` (aggregate wrapper not invoked by
      another script)

    The schema and DDL files are still important analysis evidence even though
    they are not runtime-referenced by a graph or wrapper.

## Follow-up review items

1. Decide whether the account INPUT_TABLE record format should be corrected to
   `dml/loan_account.dml` or whether the reformat input declaration should be
   changed. Validate date delimiters at the same time.
2. Review the dropped account-branch `RISK_SEGMENT` selection and confirm that
   the separate `enrich_dimensions.borrower_input` read is the intended
   authoritative source.
3. Review the CDC transform's `as_of_date` references against the intended
   snapshot schema before enabling or relying on CDC output.
4. Add or document an explicit companion SQL reference for the mart INSERT, or
   formally record that the embedded INSERT is the authoritative load SQL.
5. Confirm the intended source and unit convention for `annual_interest_rate`
   with a domain owner before using the accrued-interest result for production
   decisions.
6. Decide whether the product-reference DML label should be aligned with the
   actual `PRODUCT_DIM` record layout.
7. Replace environment-specific JIL absolute paths with deployment-resolved
   paths or document the expected runtime mount.
8. Review unreferenced disbursement/schema/reference artifacts and classify
   them as retired, future scope, or required deployment dependencies.
9. Preserve the current distinction between value lineage and selection
   dependencies: `BRANCH_DIM.BRANCH_REGION` is the branch-region value source,
   while `BRANCH_ID` and `EFFECTIVE_DATE` select the applicable reference row.
10. Keep the richer prior root OLB lineage alongside the child campaign version:
   the 6-hop child is answer-key aligned, while the 17-hop root version is
   useful for detailed field-by-field review.
