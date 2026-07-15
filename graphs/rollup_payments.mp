# Ab Initio graph export (textual representation for static lineage analysis)
graph rollup_payments {
  parameter PSET_FILE = "psets/rollup_payments.pset";
  parameter AS_OF_DATE = $AS_OF_DATE;

  component payment_input = INPUT_FILE {
    path = "$PAYMENT_STAGING_PATH";
    record_format = "dml/payment_txn.dml";
  }
  component sort_by_loan = SORT {
    key = "loan_id, payment_date, payment_id";
    input_record_format = "dml/payment_txn.dml";
  }
  component payment_rollup = ROLLUP {
    key = "loan_id";
    transform = "xfr/rollup_payments.xfr";
    output_record_format = "dml/payment_rollup.dml";
  }
  component rollup_output = OUTPUT_FILE {
    path = "$PAYMENT_ROLLUP_PATH";
    record_format = "dml/payment_rollup.dml";
  }
  link payment_input.out -> sort_by_loan.in;
  link sort_by_loan.out -> payment_rollup.in;
  link payment_rollup.out -> rollup_output.in;
}
