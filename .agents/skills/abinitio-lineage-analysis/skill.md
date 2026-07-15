---
name: abinitio-lineage-analysis
description: Repo mechanics for static Ab Initio source-to-target lineage, column-level derivation, and impact analysis in this synthetic loan-servicing estate. Supplements the !abinitio-lineage-analysis playbook.
---

## When to use this

Use this Skill whenever you are analyzing lineage, dependencies, column
derivations, or schema/logic change impact in this repository. It is the
repo-specific companion to the `!abinitio-lineage-analysis` playbook: the
playbook defines the procedure and deliverables; this Skill defines the exact
paths, syntax, and validation commands.

This estate is synthetic and static-analysis-only. Do not connect to Oracle or
Teradata, invoke `air`, or require an Ab Initio runtime.

## Layout

- `graphs/*.mp` — textual Ab Initio graph exports for static analysis.
- `xfr/*.xfr` — field-level transform exports.
- `dml/*.dml` — Ab Initio record layouts for source, intermediate, and mart
  records.
- `psets/*.pset` — graph runtime parameters.
- `sql/oracle/` — Oracle source-table DDL and extraction SQL.
- `sql/teradata/` — Teradata reference/mart DDL and reference SQL.
- `scripts/*.ksh` — environment setup and graph orchestration wrappers.
- `scheduler/loan_servicing.jil` — AutoSys-style job box and dependencies.
- `data/sample/*.dat` — deterministic delimited source/reference samples.
- `expected/` — hand-authored lineage and impact-analysis answer keys.
- `tools/validate_expected_lineage.py` — small structural answer-key validator;
  it is not a lineage extractor.

Analysis outputs should be written under a clearly named analysis/output
directory, such as `analysis/LINEAGE.json`, `analysis/LINEAGE.md`,
`analysis/IMPACT_ANALYSIS.md`, and `analysis/BUSINESS_DOCUMENTATION.md`.
Do not overwrite source artifacts or answer keys.

## Graph `.mp` conventions in this estate

The `.mp` files are intentionally textual export-style representations rather
than binary Ab Initio graph files. A graph has this general shape:

```text
graph graph_name {
  parameter PSET_FILE = "psets/graph_name.pset";
  parameter AS_OF_DATE = $AS_OF_DATE;

  component source = INPUT_TABLE {
    database = "ORACLE_LOAN_SERVICING";
    table = "SOURCE_TABLE";
    record_format = "dml/source_record.dml";
    sql_file = "sql/oracle/extract.sql";
    sql = << ... SELECT ... >>;
  }

  component transform = REFORMAT|JOIN|ROLLUP {
    transform = "xfr/transform.xfr";
    output_record_format = "dml/output_record.dml";
  }

  component target = OUTPUT_FILE|OUTPUT_TABLE { ... }
  link source.out -> transform.in;
  link transform.out -> target.in;
}
```

Parse these elements:

- `graph` name;
- `parameter` declarations and `$PARAMETER` references;
- component type and name;
- `database`, `table`, `path`, `record_format`, `transform`,
  `sql_file`, `load_mode`, and `key` properties;
- `sql = << ... >>` embedded SQL blocks;
- `link` statements and named join ports.

Graph stages in the marquee path are:

1. `extract_loan_accounts.mp`
2. `extract_payments.mp`
3. `cdc_loan_balances.mp`
4. `rollup_payments.mp`
5. `compute_outstanding_balance.mp`
6. `enrich_dimensions.mp`
7. `load_loan_portfolio_mart.mp`

`cdc_loan_balances.mp` uses `COMPARE_RECORDS_BY_KEY` on `loan_id`.
`rollup_payments.mp` sorts by loan/date/payment and uses `ROLLUP` keyed by
`loan_id`. `compute_outstanding_balance.mp` joins account snapshots to payment
rollups. `enrich_dimensions.mp` adds borrower, product, and branch data.

## XFR `.xfr` conventions

Field assignments use the Ab Initio-style syntax:

```text
out.output_field :: input.field;
out.derived_field :: expression_using(in.field, other.field);
```

Parse the left side as the output field and the right side as an expression.
Preserve all field references, constants, conditionals, joins, and arithmetic.
Comments identify transform roles but are not lineage by themselves.

Important transforms:

- `xfr/extract_loan_accounts.xfr` — source account fields into the snapshot
  record; initializes snapshot payment totals.
- `xfr/extract_payments.xfr` — normalizes posted payments.
- `xfr/cdc_loan_balances.xfr` — compare-by-key status logic.
- `xfr/rollup_payments.xfr` — initialize/accumulate payment totals by loan.
- `xfr/compute_outstanding_balance.xfr` — core interest and balance formulas.
- `xfr/enrich_dimensions.xfr` — carries balances and adds dimensions.
- `xfr/load_loan_portfolio_mart.xfr` — final mart field mapping.

The core formula is:

```text
out.outstanding_loan_balance ::
  round(
    out.original_principal
    - out.cumulative_principal_paid
    + out.accrued_interest
    - out.written_off_amount,
    2
  );
```

In the actual file, the expression references `acct.*` and
`payments.*` inputs. Trace those input aliases through the join and prior XFR
outputs; do not treat the output expression as a single-hop source mapping.

## DML `.dml` conventions

DML layouts use a record terminated by `end;`:

```text
record
  decimal("15.2") amount;
  date(",") event_date;
  string("\n") status;
end;
```

Record field declarations generally contain:

- `decimal("precision.scale") field_name;`
- `decimal("precision") field_name;`
- `string("delimiter") field_name;`
- `date("format") field_name;`

Use field order and delimiters when checking `data/sample/*.dat`. Intermediate
formats include:

- `loan_account_snapshot.dml`
- `payment_rollup.dml`
- `loan_balance_calc.dml`
- `loan_portfolio_mart.dml`

The final mart record is defined in `dml/loan_portfolio_mart.dml`; its
`outstanding_loan_balance` field maps to
`LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE`.

## SQL locations and dependency extraction

Companion SQL is located at:

- `sql/oracle/loan_servicing_schema.sql`
- `sql/oracle/extract_loan_accounts.sql`
- `sql/oracle/extract_payments.sql`
- `sql/oracle/extract_borrower.sql`
- `sql/oracle/extract_disbursements.sql`
- `sql/teradata/reference_and_mart.sql`
- `sql/teradata/read_reference_dimensions.sql`

The primary source SQL reads:

- `LOAN_ACCOUNT`
- `BORROWER`
- `LOAN_PRODUCT`
- `PAYMENT_TXN`

The Teradata side defines/reads:

- `BRANCH_DIM`
- `PRODUCT_DIM`
- `RATE_INDEX`
- `LOAN_PORTFOLIO_MART`

The same extraction SQL is embedded in the relevant `.mp` files. Compare
embedded SQL with the `sql_file` companion rather than analyzing only one copy.
Capture table aliases, selected columns, join predicates, filters, bind
parameters, and final INSERT target columns.

## PSET and orchestration conventions

PSETs use one `define` per line:

```text
define AS_OF_DATE ${AS_OF_DATE}
define TARGET_TABLE LOAN_PORTFOLIO_MART
define LOAD_MODE UPSERT
```

Resolve PSET values as runtime metadata, not as source-column lineage. Graphs
reference their PSET with `parameter PSET_FILE`, while shell wrappers pass the
graph path, PSET path, and date parameters to `air sandbox run`.

Use these files to reconstruct execution order:

- `scripts/run_extract_loan_accounts.ksh`
- `scripts/run_extract_payments.ksh`
- `scripts/run_loan_balance_flow.ksh`
- `scheduler/loan_servicing.jil`

The JIL dependency chain is:

```text
extract accounts ─┐
                  ├─> CDC + payment rollup
extract payments ─┘
        -> compute balance
        -> enrich dimensions
        -> load LOAN_PORTFOLIO_MART
```

## Marquee attribute: `OUTSTANDING_LOAN_BALANCE`

Default lineage should preserve this complete chain:

```text
LOAN_ACCOUNT.ORIGINAL_PRINCIPAL
  -> extract_loan_accounts
  -> loan_account_snapshot.original_principal

PAYMENT_TXN.PRINCIPAL_COMPONENT
  -> extract_payments
  -> payment_txn.principal_component
  -> rollup_payments
  -> payment_rollup.cumulative_principal_paid

PAYMENT_TXN.WRITTEN_OFF_AMOUNT
  -> extract_payments
  -> rollup_payments
  -> payment_rollup.written_off_amount

LOAN_ACCOUNT.ORIGINAL_PRINCIPAL
LOAN_ACCOUNT.ANNUAL_INTEREST_RATE
LOAN_ACCOUNT.ORIGINATION_DATE
LOAN_ACCOUNT.SNAPSHOT_DATE
  -> extract_loan_accounts
  -> loan_account_snapshot
  -> compute_outstanding_balance
  -> loan_balance_calc.accrued_interest

all calculated fields
  -> compute_outstanding_balance
  -> loan_balance_calc.outstanding_loan_balance
  -> enrich_dimensions
  -> load_loan_portfolio_mart
  -> LOAN_PORTFOLIO_MART.OUTSTANDING_LOAN_BALANCE
```

Formula:

```text
original_principal
- cumulative_principal_paid
+ accrued_interest
- written_off_amount
```

Accrued interest is calculated from original principal, annual interest rate,
and the day count between origination and snapshot dates using a 365-day basis.

## Ground truth and validation

Read both answer keys:

- `expected/outstanding_loan_balance_lineage.json`
  - target identity;
  - source column nodes;
  - rollup and balance-calculation hops;
  - final enrichment and mart-load hops.
- `expected/impact_analysis_example.md`
  - expected direct, downstream, and non-impact effects of renaming
    `PAYMENT_TXN.PRINCIPAL_COMPONENT`.

Run from the repository root:

```bash
python tools/validate_expected_lineage.py
```

Expected output:

```text
expected lineage answer key is structurally valid
```

The validator checks the answer-key structure and the presence of the
principal-component and balance-calculation lineage nodes. It does not derive
lineage for you. The analysis must still compare the generated lineage and
impact reports against the answer keys.

## Analysis rules

- Keep source artifacts read-only during analysis.
- Prefer explicit references from SQL, graph links, XFR expressions, DML, and
  PSETs over guesses.
- Preserve intermediate fields and multi-hop derivations.
- Distinguish table-level lineage from column-level lineage.
- Distinguish runtime parameters from source columns.
- Report missing, conflicting, or ambiguous references explicitly.
- Use US English and generic BFSI terminology.
- Do not add customer, partner, or organization-specific names.
