# Ab Initio graph export (textual representation for static lineage analysis)
graph compute_outstanding_balance {
  parameter PSET_FILE = "psets/compute_outstanding_balance.pset";
  parameter AS_OF_DATE = $AS_OF_DATE;

  component account_snapshot_input = INPUT_FILE {
    path = "$LOAN_ACCOUNT_SNAPSHOT_PATH";
    record_format = "dml/loan_account_snapshot.dml";
  }
  component payment_rollup_input = INPUT_FILE {
    path = "$PAYMENT_ROLLUP_PATH";
    record_format = "dml/payment_rollup.dml";
  }
  component join_account_payments = JOIN {
    key = "loan_id";
    left = account_snapshot_input.out;
    right = payment_rollup_input.out;
    join_type = "left_outer";
  }
  component balance_reformat = REFORMAT {
    transform = "xfr/compute_outstanding_balance.xfr";
    input_record_format = "dml/loan_account_snapshot.dml + dml/payment_rollup.dml";
    output_record_format = "dml/loan_balance_calc.dml";
  }
  component balance_output = OUTPUT_FILE {
    path = "$BALANCE_CALC_PATH";
    record_format = "dml/loan_balance_calc.dml";
  }
  link join_account_payments.out -> balance_reformat.in;
  link balance_reformat.out -> balance_output.in;
}
