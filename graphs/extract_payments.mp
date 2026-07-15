# Ab Initio graph export (textual representation for static lineage analysis)
graph extract_payments {
  parameter PSET_FILE = "psets/extract_payments.pset";
  parameter AS_OF_DATE = $AS_OF_DATE;

  component oracle_input_payment_txn = INPUT_TABLE {
    database = "ORACLE_LOAN_SERVICING";
    table = "PAYMENT_TXN";
    record_format = "dml/payment_txn.dml";
    sql_file = "sql/oracle/extract_payments.sql";
    sql = <<
      SELECT PAYMENT_ID, LOAN_ID, PAYMENT_DATE, PRINCIPAL_COMPONENT,
             INTEREST_COMPONENT, WRITTEN_OFF_AMOUNT, PAYMENT_STATUS
      FROM PAYMENT_TXN
      WHERE PAYMENT_DATE <= :AS_OF_DATE
        AND PAYMENT_STATUS = 'POSTED'
    >>;
  }

  component normalize_posted_payments = REFORMAT {
    transform = "xfr/extract_payments.xfr";
    input_record_format = "dml/payment_txn.dml";
    output_record_format = "dml/payment_txn.dml";
  }

  component payment_staging_output = OUTPUT_FILE {
    path = "$PAYMENT_STAGING_PATH";
    record_format = "dml/payment_txn.dml";
  }

  link oracle_input_payment_txn.out -> normalize_posted_payments.in;
  link normalize_posted_payments.out -> payment_staging_output.in;
}
