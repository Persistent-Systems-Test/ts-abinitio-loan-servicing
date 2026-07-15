#!/bin/ksh
set -e
. "$(dirname "$0")/setenv.ksh"
AS_OF_DATE=${1:-$(date +%Y-%m-%d)}
LOG_DIR="${AI_LOG_DIR}/extract_payments/${AS_OF_DATE}"
mkdir -p "${LOG_DIR}"
air sandbox run \
  "${AI_PROJECT_DIR}/graphs/extract_payments.mp" \
  -pset "${AI_PROJECT_DIR}/psets/extract_payments.pset" \
  -param AS_OF_DATE="${AS_OF_DATE}" \
  -log "${LOG_DIR}/extract.log"
