# Ab Initio graph export (textual representation for static lineage analysis)
graph extract_loan_accounts {
  parameter PSET_FILE = "psets/extract_loan_accounts.pset";
  parameter BATCH_DATE = $BATCH_DATE;

  component oracle_input_loan_accounts = INPUT_TABLE {
    database = "ORACLE_LOAN_SERVICING";
    table = "LOAN_ACCOUNT";
    record_format = "dml/loan_account_snapshot.dml";
    sql_file = "sql/oracle/extract_loan_accounts.sql";
    sql = <<
      SELECT la.LOAN_ID, la.BORROWER_ID, la.PRODUCT_ID, la.BRANCH_ID,
             la.ORIGINAL_PRINCIPAL, la.ANNUAL_INTEREST_RATE, la.TERM_MONTHS,
             la.ORIGINATION_DATE, la.ACCOUNT_STATUS, la.SNAPSHOT_DATE,
             b.BORROWER_NAME, b.POSTAL_CODE, b.RISK_SEGMENT,
             lp.PRODUCT_CODE, lp.PRODUCT_NAME, lp.DEFAULT_INTEREST_RATE
      FROM LOAN_ACCOUNT la
      JOIN BORROWER b ON b.BORROWER_ID = la.BORROWER_ID
      JOIN LOAN_PRODUCT lp ON lp.PRODUCT_ID = la.PRODUCT_ID
      WHERE la.SNAPSHOT_DATE = :BATCH_DATE
        AND la.ACCOUNT_STATUS IN ('OPEN', 'DELINQUENT')
    >>;
  }

  component reformat_account_snapshot = REFORMAT {
    transform = "xfr/extract_loan_accounts.xfr";
    input_record_format = "dml/loan_account.dml";
    output_record_format = "dml/loan_account_snapshot.dml";
  }

  component staging_output = OUTPUT_FILE {
    path = "$LOAN_ACCOUNT_SNAPSHOT_PATH";
    record_format = "dml/loan_account_snapshot.dml";
  }

  link oracle_input_loan_accounts.out -> reformat_account_snapshot.in;
  link reformat_account_snapshot.out -> staging_output.in;
}
