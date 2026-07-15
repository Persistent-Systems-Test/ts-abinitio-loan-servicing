import sys
from pathlib import Path

import pytest

# Make the `loan_pipeline` package importable when tests run from anywhere.
PYSPARK_DIR = Path(__file__).resolve().parents[1]
if str(PYSPARK_DIR) not in sys.path:
    sys.path.insert(0, str(PYSPARK_DIR))

REPO_ROOT = PYSPARK_DIR.parent
SAMPLE_DIR = REPO_ROOT / "data" / "sample"
DEMO_DIR = PYSPARK_DIR / "data" / "demo"


@pytest.fixture(scope="session")
def spark():
    from pyspark.sql import SparkSession

    session = (
        SparkSession.builder.appName("extract_loan_accounts_tests")
        .master("local[1]")
        .config("spark.sql.shuffle.partitions", "1")
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )
    yield session
    session.stop()
