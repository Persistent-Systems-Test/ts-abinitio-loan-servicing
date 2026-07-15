# Ab Initio graph export (textual representation for static lineage analysis)
graph cdc_loan_balances {
  parameter PSET_FILE = "psets/cdc_loan_balances.pset";
  parameter AS_OF_DATE = $AS_OF_DATE;

  component previous_snapshot = INPUT_FILE {
    path = "$PREVIOUS_SNAPSHOT_PATH";
    record_format = "dml/loan_account_snapshot.dml";
  }
  component current_snapshot = INPUT_FILE {
    path = "$CURRENT_SNAPSHOT_PATH";
    record_format = "dml/loan_account_snapshot.dml";
  }
  component compare_by_key = COMPARE_RECORDS_BY_KEY {
    key = "loan_id";
    old_port = previous_snapshot.out;
    new_port = current_snapshot.out;
    transform = "xfr/cdc_loan_balances.xfr";
    output_record_format = "dml/loan_account_snapshot.dml";
  }
  component cdc_output = OUTPUT_FILE {
    path = "$CDC_OUTPUT_PATH";
    record_format = "dml/loan_account_snapshot.dml";
  }
  link compare_by_key.out -> cdc_output.in;
}
