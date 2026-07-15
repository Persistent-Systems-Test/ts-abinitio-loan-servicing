# Column-Level Lineage — `LOAN_PORTFOLIO_MART.BRANCH_REGION`

**Target attribute:** `TERADATA_DW.LOAN_PORTFOLIO_MART.BRANCH_REGION` (`VARCHAR(40)`)
**Analysis type:** static, non-invasive. No live database, no Ab Initio runtime,
no scheduler/shell execution, no source artifact modified.
**Estate:** `Persistent-Systems-Test/ts-abinitio-loan-servicing`

---

## 1. Source-to-target story

`BRANCH_REGION` is **not derived from the Oracle loan-servicing OLTP**. It is a
**reference-dimension attribute** sourced directly from the Teradata reference
table `BRANCH_DIM`. The value is a plain **direct-map carry-forward** (no
arithmetic, no aggregation, no conditional logic) across two graph hops:

1. `enrich_dimensions` joins the balance-calc record to `BRANCH_DIM` on
   `branch_id` (filtered by effective date) and maps `BRANCH_DIM.BRANCH_REGION`
   into the mart-shaped intermediate field `loan_portfolio_mart.branch_region`.
2. `load_loan_portfolio_mart` UPSERTs that field into
   `TERADATA_DW.LOAN_PORTFOLIO_MART.BRANCH_REGION`.

The **value** originates entirely in `BRANCH_DIM.BRANCH_REGION`. The Oracle OLTP
contributes only the **join key** `BRANCH_ID` (`LOAN_ACCOUNT.BRANCH_ID`), which
selects *which* branch row — and therefore which region — is attached to each
loan. That join-key path is documented separately below because it is a
*dependency* of `BRANCH_REGION`, not its value source.

**Derivation type:** direct map / carry-forward — **value-invariant**.
**Hop count (value chain):** 2.

---

## 2. Table-level dependency inventory

| From | To | Graph | Component / mechanism | Join keys | Filters |
|---|---|---|---|---|---|
| `TERADATA_REFERENCE.BRANCH_DIM` | `loan_enriched` (`dml/loan_portfolio_mart.dml`) | `enrich_dimensions` | `branch_reference` INPUT_TABLE → `enrich_join` JOIN | `branch_id=branch_id` (+ `loan_id`,`borrower_id`,`product_id`) | `BRANCH_DIM.EFFECTIVE_DATE <= :AS_OF_DATE` |
| `loan_enriched` (`dml/loan_portfolio_mart.dml`) | `TERADATA_DW.LOAN_PORTFOLIO_MART` | `load_loan_portfolio_mart` | `enriched_input` INPUT_FILE → `mart_output` OUTPUT_TABLE (UPSERT, key `LOAN_ID`) | — | — |
| `ORACLE_LOAN_SERVICING.LOAN_ACCOUNT` | `loan_account_snapshot` | `extract_loan_accounts` | INPUT_TABLE → REFORMAT (supplies `branch_id` join key) | — | `SNAPSHOT_DATE=:BATCH_DATE`, `ACCOUNT_STATUS IN ('OPEN','DELINQUENT')` |

Referenced artifacts: `graphs/enrich_dimensions.mp`, `graphs/load_loan_portfolio_mart.mp`,
`graphs/extract_loan_accounts.mp`, `graphs/compute_outstanding_balance.mp`,
`xfr/enrich_dimensions.xfr`, `xfr/load_loan_portfolio_mart.xfr`,
`xfr/extract_loan_accounts.xfr`, `xfr/compute_outstanding_balance.xfr`,
`dml/branch_dim.dml`, `dml/loan_portfolio_mart.dml`, `dml/loan_balance_calc.dml`,
`dml/loan_account_snapshot.dml`, `sql/teradata/read_reference_dimensions.sql`,
`sql/teradata/reference_and_mart.sql`, `sql/oracle/extract_loan_accounts.sql`,
`psets/enrich_dimensions.pset`, `psets/load_loan_portfolio_mart.pset`,
`scheduler/loan_servicing.jil`, `scripts/run_loan_balance_flow.ksh`.

---

## 3. Column-level mapping table (value chain — every hop preserved)

| Seq | From (field) | To (field) | Kind | Graph | Transform | Expression / evidence | Hop type |
|---|---|---|---|---|---|---|---|
| src | `TERADATA_REFERENCE.BRANCH_DIM.BRANCH_REGION` | `branch.branch_region` | source column | `enrich_dimensions` | `sql/teradata/read_reference_dimensions.sql` | `SELECT BRANCH_ID, BRANCH_CODE, BRANCH_REGION FROM BRANCH_DIM WHERE EFFECTIVE_DATE <= :AS_OF_DATE` | read |
| 1 | `branch.branch_region` | `loan_portfolio_mart.branch_region` | intermediate | `enrich_dimensions` | `xfr/enrich_dimensions.xfr` | `out.branch_region :: branch.branch_region;` | direct map |
| 2 | `loan_portfolio_mart.branch_region` | `TERADATA_DW.LOAN_PORTFOLIO_MART.BRANCH_REGION` | target | `load_loan_portfolio_mart` | `xfr/load_loan_portfolio_mart.xfr` | `out.branch_region :: in.branch_region;` | load (UPSERT) |

### Join-key dependency chain — `branch_id` (selects the BRANCH_DIM row)

| Seq | From (field) | To (field) | Graph | Transform | Expression | Hop type |
|---|---|---|---|---|---|---|
| 1 | `ORACLE_LOAN_SERVICING.LOAN_ACCOUNT.BRANCH_ID` | `loan_account_snapshot.branch_id` | `extract_loan_accounts` | `xfr/extract_loan_accounts.xfr` | `out.branch_id :: in.branch_id;` | direct map |
| 2 | `loan_account_snapshot.branch_id` | `loan_balance_calc.branch_id` | `compute_outstanding_balance` | `xfr/compute_outstanding_balance.xfr` | `out.branch_id :: acct.branch_id;` | carry-forward |
| 3 | `loan_balance_calc.branch_id` | matched to `TERADATA_REFERENCE.BRANCH_DIM.BRANCH_ID` | `enrich_dimensions` | `enrich_join` (JOIN) | `keys = "... branch_id=branch_id"` | join key |

### Field-kind legend

- **[S] source column** — `BRANCH_DIM.BRANCH_REGION` (value); `LOAN_ACCOUNT.BRANCH_ID` / `BRANCH_DIM.BRANCH_ID` (join key).
- **[I] intermediate field** — `loan_portfolio_mart.branch_region` (enrich output), `loan_account_snapshot.branch_id`, `loan_balance_calc.branch_id`.
- **[T] target** — `LOAN_PORTFOLIO_MART.BRANCH_REGION`.
- **[P] runtime parameter** — `AS_OF_DATE`, `BATCH_DATE`, `ENVIRONMENT`, connection/path params (metadata, not lineage nodes).

---

## 4. Mermaid dataflow

```mermaid
flowchart TD
  subgraph SRC["Oracle OLTP (join key only)"]
    LA_BID["[S] LOAN_ACCOUNT.BRANCH_ID"]
  end
  subgraph REF["Teradata reference (value source)"]
    BD_REGION["[S] BRANCH_DIM.BRANCH_REGION"]
    BD_BID["[S] BRANCH_DIM.BRANCH_ID"]
  end

  LA_BID -->|"extract_loan_accounts / out.branch_id :: in.branch_id (direct)"| SNAP_BID["[I] loan_account_snapshot.branch_id"]
  SNAP_BID -->|"compute_outstanding_balance / out.branch_id :: acct.branch_id (carry-forward)"| CALC_BID["[I] loan_balance_calc.branch_id"]

  CALC_BID -->|"enrich_join key branch_id=branch_id"| JOINKEY(["JOIN on branch_id"])
  BD_BID -->|"enrich_join key branch_id=branch_id"| JOINKEY

  BD_REGION -->|"enrich_dimensions / out.branch_region :: branch.branch_region (direct map); filter EFFECTIVE_DATE <= AS_OF_DATE"| MART_REGION["[I] loan_portfolio_mart.branch_region"]
  JOINKEY -.->|"selects matching BRANCH_DIM row"| MART_REGION

  MART_REGION -->|"load_loan_portfolio_mart / out.branch_region :: in.branch_region (UPSERT)"| TGT["[T] LOAN_PORTFOLIO_MART.BRANCH_REGION"]
```

---

## 5. Findings (unresolved / ambiguous / side branches)

| ID | Type | Finding | Severity |
|---|---|---|---|
| L1 | reference-data origin | `BRANCH_REGION` originates in `BRANCH_DIM`; **no graph in this estate loads/populates `BRANCH_DIM`**, so its ultimate upstream is external (assumed pre-loaded reference data). The source-side chain terminates at `BRANCH_DIM.BRANCH_REGION`. | info |
| L2 | filter-only / unprojected | `BRANCH_DIM.EFFECTIVE_DATE` exists in `dml/branch_dim.dml` and the Teradata DDL and drives the `EFFECTIVE_DATE <= :AS_OF_DATE` filter, but is **not** projected in the SELECT and **not** mapped to any mart column — filter dependency only. | info |
| L3 | record_format label inconsistency | `extract_loan_accounts` labels its INPUT_TABLE `dml/loan_account_snapshot.dml` while the REFORMAT `input_record_format` is `dml/loan_account.dml`. Affects the `branch_id` join-key trace only; `in.branch_id` maps to Oracle `la.BRANCH_ID`, so the physical source is unambiguous. | low |
| L4 | record_format label (side branch) | `enrich_dimensions.product_reference` (table `PRODUCT_DIM`) declares `record_format = dml/loan_product.dml`; no `dml/product_dim.dml` exists. On the product branch, **not** the branch_region branch — non-impacting here. | low |
| L5 | non-impact side branch | `cdc_loan_balances` is an unconsumed side branch; does not participate in the `BRANCH_REGION` chain. | info |

---

## 6. SQL reconciliation

- `enrich_dimensions.branch_reference` embedded SQL (`SELECT BRANCH_ID, BRANCH_CODE, BRANCH_REGION FROM BRANCH_DIM WHERE EFFECTIVE_DATE <= :AS_OF_DATE`) is **consistent** with its `sql_file` companion `sql/teradata/read_reference_dimensions.sql`.
- `load_loan_portfolio_mart.mart_output` embedded INSERT lists `BRANCH_REGION` / `:BRANCH_REGION` — **consistent** with `dml/loan_portfolio_mart.dml` and the Teradata mart DDL in `sql/teradata/reference_and_mart.sql`.

---

## 7. Runtime parameters (kept distinct from source columns)

| Parameter | Graph | Role | Source |
|---|---|---|---|
| `AS_OF_DATE` | `enrich_dimensions`, `load_loan_portfolio_mart` | as-of date; `BRANCH_DIM` effective-date filter + staging paths | `psets/enrich_dimensions.pset`, `psets/load_loan_portfolio_mart.pset` |
| `BATCH_DATE` | `extract_loan_accounts` | snapshot-date filter for the extract supplying `branch_id` | `psets/extract_loan_accounts.pset` |
| `ENVIRONMENT` | enrich / load | environment selector | psets |
| `TERADATA_REFERENCE_CONNECTION` | `enrich_dimensions` | reference-DB connection (`TERADATA_REFERENCE`) | `psets/enrich_dimensions.pset` |
| `TERADATA_CONNECTION` | `load_loan_portfolio_mart` | target-DB connection (`TERADATA_DW`) | `psets/load_loan_portfolio_mart.pset` |
| `BALANCE_CALC_PATH` / `ENRICHED_LOAN_PATH` | enrich / load | intermediate staging file paths | psets |

Orchestration (static reference only): `scheduler/loan_servicing.jil` box
`BOX_LOAN_SERVICING_DAILY` runs
`JOB_EXTRACT_LOAN_ACCOUNTS → JOB_COMPUTE_OUTSTANDING_BALANCE → JOB_ENRICH_DIMENSIONS → JOB_LOAD_LOAN_PORTFOLIO_MART`.

---

## 8. Verification (GATE 1)

- **Validator:** `python tools/validate_expected_lineage.py` →
  `expected lineage answer key is structurally valid`. The answer key was **not
  modified**.
- **Answer-key applicability:** `expected/outstanding_loan_balance_lineage.json`
  targets `OUTSTANDING_LOAN_BALANCE`, so its 7-source-node / 6-hop checks **do
  not apply** to `BRANCH_REGION`. Those checks are explicitly skipped.
- **Shared structure (agreement):** the last two hops of this chain use the same
  graphs/transforms as the answer key's terminal hops —
  `enrich_dimensions` (`xfr/enrich_dimensions.xfr`) →
  `load_loan_portfolio_mart` (`xfr/load_loan_portfolio_mart.xfr`) — over the
  same mart-shaped record `dml/loan_portfolio_mart.dml` and the same UPSERT
  load. This is consistent with the answer key's enrich/load hop structure.
- **Equivalent structural self-check (performed):** every cited
  graph/XFR/DML/SQL/PSET path resolves on disk (verified), and every hop is
  backed by a quoted `out.field :: expression` assignment, an INPUT_TABLE
  `SELECT`, or a `link`/JOIN `keys` statement. No dangling nodes; the only
  source-side termination is the reference dimension `BRANCH_DIM` (finding L1).
