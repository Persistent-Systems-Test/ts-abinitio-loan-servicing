# Ab Initio graph export (textual representation for static lineage analysis)
graph enrich_dimensions {
  parameter PSET_FILE = "psets/enrich_dimensions.pset";
  parameter AS_OF_DATE = $AS_OF_DATE;

  component balance_input = INPUT_FILE {
    path = "$BALANCE_CALC_PATH";
    record_format = "dml/loan_balance_calc.dml";
  }
  component borrower_input = INPUT_TABLE {
    database = "ORACLE_LOAN_SERVICING";
    table = "BORROWER";
    record_format = "dml/borrower.dml";
    sql_file = "sql/oracle/extract_borrower.sql";
    sql = <<
      SELECT BORROWER_ID, BORROWER_NAME, POSTAL_CODE, RISK_SEGMENT, BORROWER_SINCE
      FROM BORROWER
    >>;
  }
  component product_reference = INPUT_TABLE {
    database = "TERADATA_REFERENCE";
    table = "PRODUCT_DIM";
    record_format = "dml/loan_product.dml";
    sql_file = "sql/teradata/read_reference_dimensions.sql";
    sql = <<
      SELECT PRODUCT_ID, PRODUCT_CODE, PRODUCT_NAME, DEFAULT_INTEREST_RATE, PRODUCT_CATEGORY
      FROM PRODUCT_DIM
    >>;
  }
  component branch_reference = INPUT_TABLE {
    database = "TERADATA_REFERENCE";
    table = "BRANCH_DIM";
    record_format = "dml/branch_dim.dml";
    sql_file = "sql/teradata/read_reference_dimensions.sql";
    sql = <<
      SELECT BRANCH_ID, BRANCH_CODE, BRANCH_REGION
      FROM BRANCH_DIM
      WHERE EFFECTIVE_DATE <= :AS_OF_DATE
    >>;
  }
  component enrich_join = JOIN {
    keys = "loan_id=loan_id, borrower_id=borrower_id, product_id=product_id, branch_id=branch_id";
    transform = "xfr/enrich_dimensions.xfr";
    output_record_format = "dml/loan_portfolio_mart.dml";
  }
  component enriched_output = OUTPUT_FILE {
    path = "$ENRICHED_LOAN_PATH";
    record_format = "dml/loan_portfolio_mart.dml";
  }
  link balance_input.out -> enrich_join.balance;
  link borrower_input.out -> enrich_join.borrower;
  link product_reference.out -> enrich_join.product;
  link branch_reference.out -> enrich_join.branch;
  link enrich_join.out -> enriched_output.in;
}
