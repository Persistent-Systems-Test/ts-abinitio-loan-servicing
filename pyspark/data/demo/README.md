# Broader demo dataset for the `extract_loan_accounts` parity tests

These files extend the minimal `data/sample/*.dat` inputs (kept untouched so the
lineage POC narrative stays intact) with a wider range of scenarios that
exercise the SQL join and both `WHERE` filters
(`SNAPSHOT_DATE = :BATCH_DATE`, `ACCOUNT_STATUS IN ('OPEN','DELINQUENT')`).

Layouts match `dml/loan_account.dml`, `dml/borrower.dml`, `dml/loan_product.dml`.

## `loan_account.dat` scenarios

For **`BATCH_DATE = 2024-06-30`**, the 5 surviving rows are `10001, 10002,
10003, 10004, 10007`.

| loan_id | scenario | survives 2024-06-30? |
|---|---|---|
| 10001 | OPEN, matched dims | ✅ |
| 10002 | DELINQUENT, matched dims | ✅ |
| 10003 | OPEN, matched dims | ✅ |
| 10004 | DELINQUENT, small `15000.50` principal, personal loan | ✅ |
| 10007 | OPEN, **max `9999999999999.99`** principal (DecimalType(15,2) edge) | ✅ |
| 10005 | status `CLOSED` | ❌ status filter |
| 10008 | status `PAID_OFF` | ❌ status filter |
| 10009 | status `WRITTEN_OFF` | ❌ status filter |
| 10006 | OPEN but `SNAPSHOT_DATE = 2024-05-31` | ❌ date filter (survives on 2024-05-31) |
| 10010 | DELINQUENT but `SNAPSHOT_DATE = 2024-07-31` | ❌ date filter (survives on 2024-07-31) |
| 10011 | OPEN but borrower `507` absent | ❌ inner join |
| 10012 | OPEN but product `99` absent | ❌ inner join |

## Dimension coverage

* `borrower.dat` — borrowers `501–506` (borrower `507`, referenced by `10011`,
  is intentionally absent to test the inner join).
* `loan_product.dat` — products `10, 20, 30, 40` (product `99`, referenced by
  `10012`, is intentionally absent).
