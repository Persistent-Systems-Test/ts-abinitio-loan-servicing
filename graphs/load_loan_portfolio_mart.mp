# Ab Initio graph export (textual representation for static lineage analysis)
graph load_loan_portfolio_mart {
  parameter PSET_FILE = "psets/load_loan_portfolio_mart.pset";

  component enriched_input = INPUT_FILE {
    path = "$ENRICHED_LOAN_PATH";
    record_format = "dml/loan_portfolio_mart.dml";
  }
  component mart_output = OUTPUT_TABLE {
    database = "TERADATA_DW";
    table = "LOAN_PORTFOLIO_MART";
    load_mode = "UPSERT";
    key = "LOAN_ID";
    record_format = "dml/loan_portfolio_mart.dml";
    transform = "xfr/load_loan_portfolio_mart.xfr";
    sql = <<
      INSERT INTO LOAN_PORTFOLIO_MART
      (LOAN_ID, BORROWER_ID, BORROWER_NAME, RISK_SEGMENT, PRODUCT_CODE,
       PRODUCT_NAME, BRANCH_CODE, BRANCH_REGION, ORIGINAL_PRINCIPAL,
       CUMULATIVE_PRINCIPAL_PAID, ACCRUED_INTEREST, WRITTEN_OFF_AMOUNT,
       OUTSTANDING_LOAN_BALANCE, INTEREST_RATE, BALANCE_AS_OF_DATE, ACCOUNT_STATUS)
      VALUES (:LOAN_ID, :BORROWER_ID, :BORROWER_NAME, :RISK_SEGMENT, :PRODUCT_CODE,
              :PRODUCT_NAME, :BRANCH_CODE, :BRANCH_REGION, :ORIGINAL_PRINCIPAL,
              :CUMULATIVE_PRINCIPAL_PAID, :ACCRUED_INTEREST, :WRITTEN_OFF_AMOUNT,
              :OUTSTANDING_LOAN_BALANCE, :INTEREST_RATE, :BALANCE_AS_OF_DATE, :ACCOUNT_STATUS)
    >>;
  }
  link enriched_input.out -> mart_output.in;
}
