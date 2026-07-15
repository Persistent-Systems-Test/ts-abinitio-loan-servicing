#!/bin/ksh
set -e
. "$(dirname "$0")/setenv.ksh"
AS_OF_DATE=${1:-$(date +%Y-%m-%d)}
LOG_DIR="${AI_LOG_DIR}/loan_balance_flow/${AS_OF_DATE}"
mkdir -p "${LOG_DIR}"

"$(dirname "$0")/run_extract_loan_accounts.ksh" "${AS_OF_DATE}" >"${LOG_DIR}/extract_accounts.log" 2>&1
"$(dirname "$0")/run_extract_payments.ksh" "${AS_OF_DATE}" >"${LOG_DIR}/extract_payments.log" 2>&1
air sandbox run "${AI_PROJECT_DIR}/graphs/cdc_loan_balances.mp" \
  -pset "${AI_PROJECT_DIR}/psets/cdc_loan_balances.pset" \
  -param AS_OF_DATE="${AS_OF_DATE}" -log "${LOG_DIR}/cdc.log"
air sandbox run "${AI_PROJECT_DIR}/graphs/rollup_payments.mp" \
  -pset "${AI_PROJECT_DIR}/psets/rollup_payments.pset" \
  -param AS_OF_DATE="${AS_OF_DATE}" -log "${LOG_DIR}/rollup.log"
air sandbox run "${AI_PROJECT_DIR}/graphs/compute_outstanding_balance.mp" \
  -pset "${AI_PROJECT_DIR}/psets/compute_outstanding_balance.pset" \
  -param AS_OF_DATE="${AS_OF_DATE}" -log "${LOG_DIR}/balance.log"
air sandbox run "${AI_PROJECT_DIR}/graphs/enrich_dimensions.mp" \
  -pset "${AI_PROJECT_DIR}/psets/enrich_dimensions.pset" \
  -param AS_OF_DATE="${AS_OF_DATE}" -log "${LOG_DIR}/enrich.log"
air sandbox run "${AI_PROJECT_DIR}/graphs/load_loan_portfolio_mart.mp" \
  -pset "${AI_PROJECT_DIR}/psets/load_loan_portfolio_mart.pset" \
  -param AS_OF_DATE="${AS_OF_DATE}" -log "${LOG_DIR}/load_mart.log"
