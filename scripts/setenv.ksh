#!/bin/ksh
# Shared runtime environment for the synthetic Ab Initio loan-servicing estate.
set -e

export AI_HOME=${AI_HOME:-/opt/abinitio}
export AI_PROJECT_DIR=${AI_PROJECT_DIR:-/data/projects/loan_servicing}
export AI_STAGING_DIR=${AI_STAGING_DIR:-/data/staging/loan_servicing}
export AI_LOG_DIR=${AI_LOG_DIR:-/data/logs/loan_servicing}
export AI_ENVIRONMENT=${AI_ENVIRONMENT:-dev}
export ORACLE_CONNECTION=${ORACLE_CONNECTION:-ORACLE_LOAN_SERVICING}
export TERADATA_CONNECTION=${TERADATA_CONNECTION:-TERADATA_DW}
export PATH=${AI_HOME}/bin:${PATH}

mkdir -p "${AI_STAGING_DIR}" "${AI_LOG_DIR}"
