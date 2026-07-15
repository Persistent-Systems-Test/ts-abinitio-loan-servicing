---
name: attribute-lineage-analysis
description: Reusable, non-invasive procedure for static column-level lineage, business documentation, and change-impact analysis of ANY mart attribute in this synthetic Ab Initio loan-servicing estate. Parameterized on a target mart column and an optional proposed change. Produces a fixed set of deliverables under analysis/, gated by an answer-key check and an in-browser visualization test. Companion to the !abinitio-lineage-analysis playbook and the abinitio-lineage-analysis Skill.
---

## When to use this

Invoke this Skill whenever you must trace where a **reporting-mart attribute
comes from**, document it for business stakeholders, or assess the blast radius
of a proposed schema/logic change in this estate. It generalizes the
`OUTSTANDING_LOAN_BALANCE` walkthrough to **any mart column** while keeping the
same procedure, deliverable formats, and validation gates.

It is the procedural companion to the repo-specific
`abinitio-lineage-analysis` Skill (which documents exact paths and file
syntax). Read that Skill for estate mechanics; read this one for the end-to-end
method and gates.

**This estate is synthetic and static-analysis-only.** Never connect to Oracle
or Teradata, never invoke `air`, never require an Ab Initio runtime, and never
modify any source artifact or answer key (`graphs/`, `xfr/`, `dml/`, `sql/`,
`psets/`, `scripts/`, `scheduler/`, `expected/`, `tools/`). All new files go
under `analysis/`.

## Parameters (inputs)

| Parameter | Meaning | Default |
|---|---|---|
| `TARGET_ATTRIBUTE` | Fully-qualified mart column to analyze, e.g. `TERADATA_DW.LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` | `OUTSTANDING_LOAN_BALANCE` |
| `PROPOSED_CHANGE` | Optional change to impact-assess, e.g. `rename PAYMENT_TXN.PRINCIPAL_COMPONENT to PRINCIPAL_PAID_AMOUNT` | rename `PAYMENT_TXN.PRINCIPAL_COMPONENT` → `PRINCIPAL_PAID_AMOUNT` |
| `OUTPUT_DIR` | Where deliverables are written | `analysis/` |

If the requester supplies alternatives, substitute them throughout. When
`TARGET_ATTRIBUTE` differs from the default, the checked-in
`expected/outstanding_loan_balance_lineage.json` answer key **no longer fully
applies** — see "Validation gates" for how to adapt.

## Estate file conventions (where evidence lives)

Parse **only** the checked-in text artifacts; treat them as the source of truth.

- `graphs/*.mp` — textual Ab Initio graph exports. Parse: `graph` name;
  `parameter`/`$PARAM` refs and `PSET_FILE`; component type+name
  (`INPUT_TABLE`, `INPUT_FILE`, `REFORMAT`, `JOIN`, `ROLLUP`, CDC
  `COMPARE_RECORDS_BY_KEY`, `OUTPUT_FILE`, `OUTPUT_TABLE`); `database`,
  `table`, `path`, `record_format`, `output_record_format`, `transform`,
  `sql_file`, `load_mode`, `key`; embedded `sql = << ... >>` blocks; `link`
  statements with named join ports.
- `xfr/*.xfr` — one rule per `out.field :: expression;`. Left = output field,
  right = expression. Capture direct maps, constants, conditionals, join-alias
  references (`acct.*`, `payments.*`, `balance.*`, …), rollup init/accumulate,
  aggregations, and arithmetic. Comments are role hints, not lineage.
- `dml/*.dml` — record layouts terminated by `end;`:
  `decimal("p.s")`, `decimal("p")`, `string("delim")`, `date("fmt")`. Capture
  field order, precision/scale, delimiters, and date formats.
- `sql/oracle/*.sql`, `sql/teradata/*.sql` — DDL, extraction SELECTs, and mart
  DDL/INSERT targets. Capture tables, columns, join predicates, filters, bind
  params (`:AS_OF_DATE`, `:BATCH_DATE`), and INSERT target columns.
- `psets/*.pset` — one `define KEY VALUE` per line. **Runtime metadata, not
  source-column lineage.** Keep separate from the column graph.
- `scripts/*.ksh`, `scheduler/*.jil` — reconstruct execution order and job
  dependencies (a JIL box wrapping the extract → rollup/CDC → compute → enrich
  → load chain).
- `expected/` — hand-authored answer keys (lineage JSON + impact markdown).
- `tools/validate_expected_lineage.py` — structural answer-key validator; it is
  **not** a lineage extractor.

Canonical marquee path (the default flow; a different `TARGET_ATTRIBUTE` may use
a subset or different stages):
`extract_loan_accounts` · `extract_payments` · `cdc_loan_balances` ·
`rollup_payments` · `compute_outstanding_balance` · `enrich_dimensions` ·
`load_loan_portfolio_mart`.

## Procedure

### Step 0 — Orient
Confirm `TARGET_ATTRIBUTE` and `PROPOSED_CHANGE` (use defaults if unspecified).
Read `README.md`, the `abinitio-lineage-analysis` Skill, and **both answer keys**
before writing any conclusion. Inventory and count graphs, XFRs, DMLs, SQL,
PSETs, scripts, and JIL. Confirm static-analysis-only.

### Step 1 — Extract evidence (work backward from the mart)
1. Find the mart column in `dml/*_mart.dml` and the Teradata mart DDL / final
   `xfr/load_*.xfr` mapping. That is your terminal node.
2. Walk **backward** through each graph's XFR output→input, following join
   aliases and `link` ports, until you reach physical source columns in
   `sql/oracle/*` / `sql/teradata/*`. Record every intermediate stage column.
3. For each graph, reconcile the embedded `sql = << >>` against its `sql_file`
   companion; report any discrepancy rather than picking one silently.
4. Resolve every referenced DML/XFR/PSET/SQL/graph path. Missing/renamed/
   conflicting references are **findings**, not assumptions.

### Step 2 — Produce `LINEAGE.json` + `LINEAGE.md`
Formats are specified in "Deliverable formats" below. Preserve **every hop** —
never collapse `source → … → mart` into a single edge.

### Step 3 — Validate (GATE 1, see "Validation gates")
Run the structural validator and diff the generated `TARGET_ATTRIBUTE` chain
against the answer key (or perform the adapted structural check for a
non-default attribute). Record the result in `LINEAGE.md`.

### Step 4 — Produce `IMPACT_ANALYSIS.md` for `PROPOSED_CHANGE`
Sections: change definition; **direct** impacts (DDL, extraction SQL, embedded
SELECT + graph output port, XFR mapping, DML, first consuming graph/XFR);
**downstream** impacts (each intermediate field, derived column, mart column,
final load, dependent docs) — traced hop by hop; **non-impacts** (paths that do
not depend on the changed object); **recommended validation**. Cross-check
against `expected/impact_analysis_example.md` when the change is the default
rename; note agreement/deviations. Keep direct references distinct from
transitive effects. A pure rename that does not change values must be stated as
value-invariant (only names/refs change).

### Step 5 — Produce `BUSINESS_DOCUMENTATION.md`
Plain-language for a non-technical BFSI reader: what the mart represents; field
meanings; the business meaning of `TARGET_ATTRIBUTE`; the calculation narrative
in plain English; data freshness / as-of-date behavior; synthetic-data caveats.
Keep technical table/column names in a mapping-table appendix.

### Step 6 — Build `lineage_viz.html`
Self-contained, single-file, **no network dependencies** (inline JS/CSS, inline
JSON). Render every node/hop of the `TARGET_ATTRIBUTE` chain as a clickable
directed graph; clicking a node/edge reveals graph, XFR transform, stage column,
and formula/aggregation rule. Distinguish node types (source / intermediate /
derived / target / parameter) by **shape + text tag, not color alone**. Use
`templates/lineage_viz_template.html` as the starting scaffold (auto-layouts by
a `layer` field, so it works for any attribute) and replace its embedded
`NODES`/`EDGES` with your chain.

### Step 7 — Browser verification (GATE 2, see "Validation gates")
Open `lineage_viz.html` in the browser and click through **every source node and
every hop in order**, confirming each detail panel matches `LINEAGE.json` / the
answer key.

**A real screen recording is MANDATORY.** Before you start clicking, begin an
actual screen recording of your live desktop/browser session (use the
environment's screen-recording capability — e.g. `recording_start` /
`recording_stop`), perform the entire ordered click-through while it records, and
stop it at the end so it captures the real, continuous interaction. The
recording must be a genuine capture of the on-screen session — **not** a montage
stitched together from static screenshots (e.g. via `ffmpeg`), and **not** a
headless/off-screen Playwright capture. Save the resulting video (`.mp4` or
animated `.webp`) under `OUTPUT_DIR/browser_test/` and reference it by path in
`BROWSER_TEST.md`. Also capture an ordered screenshot per state as supplementary
evidence. If GATE 2 has no committed screen-recording file, the gate is NOT
satisfied. Fix any defect and re-verify (re-record after fixes).

## Deliverable formats

All under `OUTPUT_DIR` (default `analysis/`):

- **`LINEAGE.json`** — machine-readable. Required top-level keys:
  `metadata` (target_attribute, generated_by, analysis_type),
  `systems` (source/reference/target), `graph_nodes`, `table_edges`
  (with join_keys, filters, bind_params), a per-attribute lineage object
  containing `source_column_nodes` (each `{column, graph, transform,
  stage_column}`) and `column_edges`/`hops` (each `{from, to, graph, transform,
  stage_column, hop_type, rule|formula}`), `runtime_parameters` (kept separate),
  `orchestration`, `sql_reconciliation`, and `limitations_and_unresolved`.
  Hop types: `direct map`, `conditional map`, `aggregation (rollup)`,
  `arithmetic derivation`, `carry-forward`, `load (UPSERT)`.
- **`LINEAGE.md`** — source-to-target narrative; table-level inventory;
  column-level mapping table; a **Mermaid `flowchart TD`** (no colors, all
  labels quoted); a field-kind legend (source column / intermediate / derived /
  runtime parameter); findings table; the GATE 1 result; a browser-test summary.
- **`IMPACT_ANALYSIS.md`** — the 5 sections above + answer-key cross-check.
- **`BUSINESS_DOCUMENTATION.md`** — plain-language doc + technical appendix.
- **`lineage_viz.html`** — interactive single-file viz (see Step 6).
- **`BROWSER_TEST.md`** — what was clicked, what was verified, defects
  found/fixed, with embedded screenshots and a link to the **mandatory screen
  recording** (a real capture of the live session, not a screenshot montage);
  explicit PASS/FAIL.
- **`browser_test/` screen recording** — a genuine `.mp4`/`.webp` screen
  recording of the live click-through (REQUIRED; see Step 7 / GATE 2).
- Helper (optional but recommended): a read-only
  `verify_against_answer_key.py` diffing the generated chain vs the answer key
  (scaffold in `templates/`).

Do **not** build a general lineage-extraction product — the deliverables above
are the output.

## Validation gates (mandatory)

**GATE 1 — answer-key check.** From repo root:
```bash
python tools/validate_expected_lineage.py     # -> "expected lineage answer key is structurally valid"
```
Then diff the generated chain against the answer key:
- Default `OUTSTANDING_LOAN_BALANCE`: confirm all **7 source nodes**
  (`LOAN_ACCOUNT.ORIGINAL_PRINCIPAL`, `PAYMENT_TXN.PRINCIPAL_COMPONENT`,
  `PAYMENT_TXN.PAYMENT_DATE`, `PAYMENT_TXN.WRITTEN_OFF_AMOUNT`,
  `LOAN_ACCOUNT.ANNUAL_INTEREST_RATE`, `LOAN_ACCOUNT.ORIGINATION_DATE`,
  `LOAN_ACCOUNT.SNAPSHOT_DATE`) and all **6 hops** (two rollup outputs,
  accrued_interest, outstanding_loan_balance, enrich carry, load) reproduce with
  matching `graph`/`transform`/`stage_column`. The `templates/`
  `verify_against_answer_key.py` scaffold automates this diff.
- Non-default attribute: the outstanding-balance answer key does not apply.
  State which checks are skipped and perform an **equivalent structural
  self-check** from the artifacts (every hop resolves to a real graph/XFR/DML/
  SQL reference; no dangling nodes; formula inputs all trace to source columns).

**Never edit the answer key to force a match.** A mismatch is a finding to
investigate in your analysis, not to paper over.

**GATE 2 — in-browser viz test.** The lineage is not "done" until every source
node and every hop has been clicked in `lineage_viz.html` and each detail panel
verified against `LINEAGE.json` / the answer key. This click-through MUST be
captured as a **real screen recording** of the live browser session (via the
environment's screen-recording tool — not a montage assembled from screenshots
and not a headless capture), committed under `browser_test/`, and summarized
(PASS/FAIL) in `BROWSER_TEST.md`. **If there is no committed screen-recording
video, GATE 2 fails** regardless of screenshots.

Both gates must pass before opening a PR.

## Pitfalls (observed — check each explicitly)

- **CDC is a side branch.** `cdc_loan_balances` output is NOT consumed by
  `compute_outstanding_balance` (which reads the extract snapshot path), and its
  XFR references an `as_of_date` field absent from the snapshot DML. Do not wire
  CDC status into the balance chain; flag it as an unconsumed side branch.
- **Inconsistent record-format labels.** `extract_loan_accounts` labels its
  INPUT_TABLE with one DML but the REFORMAT input uses another
  (`loan_account_snapshot.dml` vs `loan_account.dml`). Trace the XFR `in.*`
  fields to decide the real record; report the labeling inconsistency.
- **Dropped-then-re-sourced dimensions.** Extraction SQL may SELECT columns the
  XFR drops; borrower/product/branch dimensions are re-sourced later in
  `enrich_dimensions`. Don't record a lineage edge the XFR doesn't actually
  emit.
- **Join aliases bind by position/port, not by name.** In
  `compute_outstanding_balance`, `acct.*` / `payments.*` resolve via the JOIN's
  input ports. Resolve aliases through links before trusting a name.
- **Shared DML across systems.** A single DML may describe both an Oracle-staged
  record and a Teradata-facing record; don't assume one system from the layout
  alone.
- **Multi-hop preservation.** Keep
  `payment_txn.principal_component → payment_rollup.cumulative_principal_paid →
  loan_balance_calc.cumulative_principal_paid → loan_portfolio_mart.outstanding_loan_balance
  → LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE` as distinct hops. Never
  shortcut source→mart.
- **Runtime params ≠ lineage.** PSET dates/paths/connections are metadata; keep
  them out of the column graph.
- **Viz: color-blind-safe typing.** Node type must be readable from shape + a
  `[S]`/`[I]`/`[fx]`/`[T]`/`[P]` tag, not color alone.
- **Viz: offscreen nodes.** Wide chains scroll horizontally — scroll the graph
  pane (or use the ordered-walkthrough list) to reach enrich/load nodes during
  the browser test.
- **Viz: file:// only.** Embed the lineage JSON inline; do not `fetch()` a
  sibling file or a CDN, or the page breaks when opened directly.

## Analysis rules

- Keep all source artifacts and answer keys read-only.
- Prefer explicit references (SQL, links, XFR, DML, PSET) over inference.
- Distinguish table-level vs column-level lineage, and source columns vs
  intermediate vs derived fields vs runtime parameters.
- Report missing/conflicting/ambiguous references explicitly as findings.
- Use US English and generic BFSI terminology; add no customer/partner/org
  names. In PRs, do not include user-identifying info (e.g. requester email).
