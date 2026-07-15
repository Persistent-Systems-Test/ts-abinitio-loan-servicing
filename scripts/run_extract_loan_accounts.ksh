#!/bin/ksh
set -e
. "$(dirname "$0")/setenv.ksh"
BATCH_DATE=${1:-$(date +%Y-%m-%d)}
LOG_DIR="${AI_LOG_DIR}/extract_loan_accounts/${BATCH_DATE}"
mkdir -p "${LOG_DIR}"
air sandbox run \
  "${AI_PROJECT_DIR}/graphs/extract_loan_accounts.mp" \
  -pset "${AI_PROJECT_DIR}/psets/extract_loan_accounts.pset" \
  -param BATCH_DATE="${BATCH_DATE}" \
  -log "${LOG_DIR}/extract.log"
