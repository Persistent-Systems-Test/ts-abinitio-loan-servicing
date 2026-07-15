# New Engineer Onboarding

## 1. Project overview

This repository is a synthetic Ab Initio estate for demonstrating static,
column-level data lineage and schema-change impact analysis. It models a
retail loan-servicing pipeline that extracts loan and payment data from Oracle,
processes it through Ab Initio graph exports, and loads a Teradata reporting
mart.

The repository is deliberately self-contained. The checked-in artifacts
contain graph wiring, embedded SQL, DML record layouts, and field-level XFR
expressions, so lineage can be studied from files without a live Oracle
database, Teradata database, Ab Initio runtime, or customer data. The
`air sandbox run` commands in the shell scripts and scheduler are runtime
documentation; they are not expected to run in this checkout.

The primary demonstration target is
`TERADATA_DW.LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE`. Its formula is:

```text
ORIGINAL_PRINCIPAL
- CUMULATIVE_PRINCIPAL_PAID
+ ACCRUED_INTEREST
- WRITTEN_OFF_AMOUNT
```

The project is a static-analysis demonstration, not a production ETL
implementation and not a lineage-extraction product.

## 2. Repository tour

All paths below are relative to the repository root.

| Directory or file | What it contains and why it matters |
|---|---|
| `README.md` | Architecture summary, seven-stage flow, artifact map, and the marquee balance-lineage story. Start here. |
| `graphs/` | Seven textual Ab Initio graph exports (`.mp`). They define components, links, record-format references, embedded SQL, transforms, source/target systems, and runtime parameters. |
| `xfr/` | Seven field-level transform exports (`.xfr`). Rules use `out.field :: expression`; these are the most direct evidence for column mappings, constants, aggregations, and formulas. |
| `dml/` | Ten record layouts (`.dml`) for Oracle inputs, intermediate records, reference data, and the mart-shaped output. They define field names, order, precision/scale, and delimiters/date formats. |
| `sql/oracle/` | Oracle source DDL and extraction SQL for loan accounts, borrowers, payments, and disbursements. |
| `sql/teradata/` | Teradata reference-dimension reads plus reference and mart DDL. |
| `expected/` | Hand-authored answer keys: `outstanding_loan_balance_lineage.json` and `impact_analysis_example.md`. Use these as validation expectations, not as extracted output. |
| `tools/` | Python utilities for structural checks. Currently this contains `validate_expected_lineage.py`; it validates the answer key and is not a lineage extractor. |
| `data/sample/` | Small deterministic `.dat` files matching selected DML layouts. They are useful for understanding record shapes, but no local runner is provided. |
| `psets/` | Seven parameter-set files. They define dates, staging paths, graph names, connections, keys, and other runtime metadata. They are not source-column lineage. |
| `scripts/` | KornShell runtime wrappers: individual extracts, the complete balance flow, and shared environment setup in `setenv.ksh`. |
| `scheduler/` | `loan_servicing.jil`, an AutoSys job box showing production-like dependencies and execution order. |
| `analysis/` | Intended location for generated lineage and impact-analysis artifacts. It is not present in the initial checkout. |
| `docs/` | Team documentation. This onboarding guide is the first document here. |
| `LICENSE` | Repository license. |

## 3. Key concepts

### Static lineage

Static lineage is reconstructed from checked-in text artifacts rather than by
executing graphs or querying databases. Read graph components and links,
follow each XFR expression, reconcile the referenced DML, and use SQL to
identify physical source and target columns.

### Terminal node and hop

The **terminal node** is the final destination column being analyzed:
`TERADATA_DW.LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE`. A **hop** is one
documented movement or derivation between stages. Preserve every hop instead
of shortcutting directly from a source column to the mart:

```text
PAYMENT_TXN.PRINCIPAL_COMPONENT
  -> payment_txn.principal_component
  -> payment_rollup.cumulative_principal_paid
  -> loan_balance_calc.cumulative_principal_paid
  -> loan_balance_calc.outstanding_loan_balance
  -> loan_portfolio_mart.outstanding_loan_balance
  -> LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE
```

### The marquee attribute

`OUTSTANDING_LOAN_BALANCE` is calculated in
`xfr/compute_outstanding_balance.xfr` from original principal, cumulative
principal paid, accrued interest, and written-off amount. Accrued interest
also depends on annual interest rate, origination date, and snapshot date.
The answer key lists seven source-column nodes and six named hops for this
lineage.

### CDC side branch

`graphs/cdc_loan_balances.mp` compares previous and current snapshots by
`loan_id` using `xfr/cdc_loan_balances.xfr`. The scheduler runs it after account
extraction, but its `$CDC_OUTPUT_PATH` is not consumed by
`compute_outstanding_balance.mp`; that graph reads
`$LOAN_ACCOUNT_SNAPSHOT_PATH` directly. Treat CDC as an unconsumed side branch,
not as an undocumented edge in the balance lineage.

There is also a static consistency issue to be aware of: the CDC transform
references `new.as_of_date`, while `dml/loan_account_snapshot.dml` defines
`snapshot_date`, not `as_of_date`. Record this as a finding during analysis
rather than silently changing an artifact.

### DML labeling and record formats

DML files describe field layouts, but graph labels must be checked against the
actual transform expressions. For example,
`graphs/extract_loan_accounts.mp` labels its input table with
`dml/loan_account_snapshot.dml`, while its reformat input is labeled
`dml/loan_account.dml`. The XFR reads `in.*` fields that match the loan-account
layout, so this mismatch is a labeling finding. Do not resolve it by editing
source artifacts during analysis.

### Multi-hop derivation

The balance is intentionally not a one-step mapping. Payments are normalized
in `xfr/extract_payments.xfr`, aggregated by loan in
`xfr/rollup_payments.xfr`, joined to the account snapshot, and then used by
`xfr/compute_outstanding_balance.xfr`. Keep aggregation, arithmetic
derivation, enrichment carry-forward, and final load as separate hops.

### Impact assessment

Impact assessment walks forward from a changed source field and identifies
direct references, derived intermediate fields, the mart column, and dependent
documentation. `expected/impact_analysis_example.md` demonstrates renaming
`PAYMENT_TXN.PRINCIPAL_COMPONENT` to
`PAYMENT_TXN.PRINCIPAL_PAID_AMOUNT`. It distinguishes direct impacts (DDL,
SQL, graph metadata, XFR, and DML) from downstream effects on cumulative
principal paid and outstanding balance, and from non-impacted principal,
interest-rate, borrower, branch, and product paths.

### Answer-key checks

`expected/outstanding_loan_balance_lineage.json` is the ground-truth
structure for the marquee example. `tools/validate_expected_lineage.py`
checks its target table and column, minimum node count, the principal-payment
source node, and the compute graph hop. It does not discover lineage or
validate every possible graph reference.

### Lineage visualization and backward walk

A lineage visualization is an analysis deliverable, not a checked-in runtime
component in this repository. A useful visualization should show typed
source, intermediate, derived, and terminal nodes with directed edges and
details for each graph/XFR/formula. A **backward walk** starts at the terminal
mart column, follows the final load mapping, then enrichment, calculation,
rollup, and extraction mappings until it reaches Oracle source columns. This
is the safest way to preserve all hops and avoid adding columns that are
selected in SQL but dropped by an XFR.

### PSET metadata

PSET files contain execution metadata such as `AS_OF_DATE`, `BATCH_DATE`,
staging paths, connection names, graph names, keys, load mode, and the balance
formula label. Keep these parameters separate from column-level lineage:
dates and paths control execution, but they are not source columns.

## 4. End-to-end data flow

The logical flow is:

```text
Oracle sources
  -> extract_loan_accounts       -> loan account snapshot
  -> extract_payments            -> normalized payment staging
  -> rollup_payments             -> payment rollup by loan
  -> compute_outstanding_balance -> balance calculation
  -> enrich_dimensions           -> mart-shaped enriched record
  -> load_loan_portfolio_mart    -> Teradata LOAN_PORTFOLIO_MART
```

The account extract reads `LOAN_ACCOUNT`, joining `BORROWER` and
`LOAN_PRODUCT`; it filters by snapshot date and open/delinquent status. The
payment extract reads posted `PAYMENT_TXN` rows through the as-of date.
`rollup_payments` sorts by loan and payment sequence, then accumulates
principal, interest, and write-offs.

`compute_outstanding_balance` left-joins the account snapshot and payment
rollup by `loan_id`. Its transform calculates accrued interest using
`days_between(origination_date, snapshot_date) / 365.0`, then calculates the
outstanding balance. `enrich_dimensions` carries balance fields and joins
borrower data from Oracle plus product and branch references from Teradata.
The final graph upserts the enriched record into
`TERADATA_DW.LOAN_PORTFOLIO_MART` by `LOAN_ID`.

The AutoSys dependencies in `scheduler/loan_servicing.jil` are:

```text
extract accounts -> CDC
extract payments -> payment rollup
CDC + payment rollup -> balance calculation -> enrichment -> mart load
```

The CDC output is scheduled as a dependency but is not an input path to the
balance graph in the checked-in graph exports; this distinction matters for
lineage.

## 5. Running validation locally

From the repository root, run:

```bash
python tools/validate_expected_lineage.py
```

Expected output:

```text
expected lineage answer key is structurally valid
```

This command only uses Python's standard library and the checked-in JSON
answer key. It does not need Oracle, Teradata, Ab Initio, `air`, or shell
runtime setup.

For orientation, inspect the validation source:

```bash
sed -n '1,240p' tools/validate_expected_lineage.py
```

Do not run the graph commands as part of local onboarding. The scripts call
`air sandbox run` and assume an Ab Initio installation plus paths such as
`/data/projects/loan_servicing`; those dependencies are intentionally absent
from this static-analysis checkout.

## 6. Key files and reading order

Recommended first pass:

1. `README.md`
2. `expected/outstanding_loan_balance_lineage.json`
3. `expected/impact_analysis_example.md`
4. `graphs/load_loan_portfolio_mart.mp` and `xfr/load_loan_portfolio_mart.xfr`
5. `dml/loan_portfolio_mart.dml`
6. `graphs/enrich_dimensions.mp` and `xfr/enrich_dimensions.xfr`
7. `graphs/compute_outstanding_balance.mp` and
   `xfr/compute_outstanding_balance.xfr`
8. `dml/loan_balance_calc.dml` and `dml/payment_rollup.dml`
9. `graphs/rollup_payments.mp` and `xfr/rollup_payments.xfr`
10. `graphs/extract_payments.mp`, `xfr/extract_payments.xfr`,
    `sql/oracle/extract_payments.sql`, and `dml/payment_txn.dml`
11. `graphs/extract_loan_accounts.mp`, `xfr/extract_loan_accounts.xfr`,
    `sql/oracle/extract_loan_accounts.sql`, and the account DMLs
12. `scheduler/loan_servicing.jil`, `scripts/run_loan_balance_flow.ksh`,
    and `scripts/setenv.ksh`
13. All remaining SQL, DML, PSET, and sample-data files as needed

Useful evidence pointers include:

- Balance formula: `xfr/compute_outstanding_balance.xfr`
- Final target mapping: `xfr/load_loan_portfolio_mart.xfr`
- Teradata target DDL and insert context:
  `sql/teradata/reference_and_mart.sql` and
  `graphs/load_loan_portfolio_mart.mp`
- Payment source query: `sql/oracle/extract_payments.sql`
- Payment aggregation: `xfr/rollup_payments.xfr`
- Execution dependencies: `scheduler/loan_servicing.jil`
- Runtime metadata: `psets/*.pset`
- Validation implementation: `tools/validate_expected_lineage.py`
- Reusable lineage-analysis procedures:
  `.agents/skills/attribute-lineage-analysis/SKILL.md` and
  `.agents/skills/abinitio-lineage-analysis/SKILL.md` (companions to the
  `!abinitio-lineage-analysis` playbook)

## 7. Day 1 checklist

- [ ] Clone or open the repository and confirm `git status` is clean.
- [ ] Read `README.md` and this guide.
- [ ] Confirm the project is static-analysis-only; do not configure live
      database credentials or attempt to run `air`.
- [ ] Run `python tools/validate_expected_lineage.py` from the repository
      root and compare its output with the expected message above.
- [ ] Read both files under `expected/`.
- [ ] Trace the terminal node backward from
      `LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE`.
- [ ] Identify the four arithmetic inputs and the three additional
      accrued-interest inputs.
- [ ] Follow `PAYMENT_TXN.PRINCIPAL_COMPONENT` through normalization,
      rollup, balance calculation, enrichment, and final load.
- [ ] Note the CDC side branch and the two record-format/reference findings
      described above.
- [ ] Pick one graph and reconcile its embedded SQL, XFR, DML, and PSET
      references.

## 8. Week 1 checklist

- [ ] Build a table-level flow map for all Oracle, Teradata reference, and
      Teradata mart objects in `sql/`.
- [ ] Produce a column-level backward walk for
      `OUTSTANDING_LOAN_BALANCE`, retaining every intermediate hop.
- [ ] Compare your walk with
      `expected/outstanding_loan_balance_lineage.json`; investigate
      differences rather than changing the answer key.
- [ ] Reproduce the rename impact assessment in
      `expected/impact_analysis_example.md` and separate direct,
      downstream, and non-impact paths.
- [ ] Inspect all seven `.mp`, seven `.xfr`, ten `.dml`, seven `.pset`, four
      `.ksh`, and one `.jil` artifact groups.
- [ ] Use `data/sample/` to inspect representative record values and compare
      them with the relevant DML field order.
- [ ] Create a small lineage visualization or analysis artifact under
      `analysis/` if assigned; distinguish source, intermediate, derived,
      terminal, and runtime-parameter nodes.
- [ ] Review findings with a teammate, especially the unconsumed CDC branch,
      the `as_of_date`/`snapshot_date` mismatch, and the account-input DML
      label mismatch.
