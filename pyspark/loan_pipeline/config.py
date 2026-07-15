"""Runtime configuration replacing the Ab Initio PSET ``define`` directives.

The PSET ``psets/extract_loan_accounts.pset`` declares::

    define BATCH_DATE ${BATCH_DATE}
    define ORACLE_CONNECTION ORACLE_LOAN_SERVICING
    define LOAN_ACCOUNT_SNAPSHOT_PATH ${AI_STAGING_DIR}/loan_account/${BATCH_DATE}

Those are reproduced here as a small config object populated from a YAML/JSON
file and/or CLI arguments.
"""

from __future__ import annotations

import datetime
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional

SOURCE_SAMPLE = "sample"
SOURCE_JDBC = "jdbc"

# BATCH_DATE is interpolated into the pushed-down Oracle SQL, so it must be a
# strict ISO date (YYYY-MM-DD) and nothing else — this closes the SQL-injection
# vector of an arbitrary string reaching the query.
_BATCH_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def validate_batch_date(value: str) -> str:
    """Return ``value`` if it is a valid ``YYYY-MM-DD`` date, else raise."""
    if not isinstance(value, str) or not _BATCH_DATE_RE.match(value):
        raise ValueError(
            f"batch_date must be an ISO date string 'YYYY-MM-DD', got {value!r}"
        )
    try:
        datetime.date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"batch_date is not a valid calendar date: {value!r}") from exc
    return value


@dataclass
class JdbcConfig:
    """Connection details for the live-Oracle pushdown path (optional)."""

    url: Optional[str] = None
    driver: str = "oracle.jdbc.OracleDriver"
    user: Optional[str] = None
    password: Optional[str] = None
    # Path to the verbatim SQL query file (sql/oracle/extract_loan_accounts.sql).
    sql_file: Optional[str] = None
    connection_name: str = "ORACLE_LOAN_SERVICING"

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "JdbcConfig":
        return cls(
            url=data.get("url"),
            driver=data.get("driver", cls.driver),
            user=data.get("user"),
            password=data.get("password"),
            sql_file=data.get("sql_file"),
            connection_name=data.get("connection_name", cls.connection_name),
        )


@dataclass
class SampleConfig:
    """Locations of the checked-in delimited source samples."""

    loan_account_path: Optional[str] = None
    borrower_path: Optional[str] = None
    loan_product_path: Optional[str] = None

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SampleConfig":
        return cls(
            loan_account_path=data.get("loan_account_path"),
            borrower_path=data.get("borrower_path"),
            loan_product_path=data.get("loan_product_path"),
        )


@dataclass
class JobConfig:
    """Top-level job configuration.

    Attributes
    ----------
    batch_date:
        Value bound to ``:BATCH_DATE`` in the SQL and to the ``${BATCH_DATE}``
        segment of the staging path. Format ``YYYY-MM-DD``.
    source_type:
        ``"sample"`` (default, for local reproducibility) or ``"jdbc"``.
    staging_root:
        Replaces ``${AI_STAGING_DIR}``.
    output_format:
        Spark writer format for the staging output (default ``parquet``).
    """

    batch_date: str
    source_type: str = SOURCE_SAMPLE
    staging_root: str = "./_staging/loan_servicing"
    output_format: str = "parquet"
    sample: SampleConfig = field(default_factory=SampleConfig)
    jdbc: JdbcConfig = field(default_factory=JdbcConfig)

    def __post_init__(self) -> None:
        validate_batch_date(self.batch_date)

    @property
    def loan_account_snapshot_path(self) -> str:
        """Reproduces ``${AI_STAGING_DIR}/loan_account/${BATCH_DATE}``."""
        return str(Path(self.staging_root) / "loan_account" / self.batch_date)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "JobConfig":
        if "batch_date" not in data or not data["batch_date"]:
            raise ValueError("config is missing required 'batch_date'")
        return cls(
            batch_date=str(data["batch_date"]),
            source_type=data.get("source_type", SOURCE_SAMPLE),
            staging_root=data.get("staging_root", cls.staging_root),
            output_format=data.get("output_format", cls.output_format),
            sample=SampleConfig.from_dict(data.get("sample", {}) or {}),
            jdbc=JdbcConfig.from_dict(data.get("jdbc", {}) or {}),
        )

    @classmethod
    def load(cls, path: str) -> "JobConfig":
        """Load config from a YAML or JSON file."""
        text = Path(path).read_text()
        suffix = Path(path).suffix.lower()
        if suffix in (".yaml", ".yml"):
            import yaml  # imported lazily so JSON-only users need no PyYAML

            data = yaml.safe_load(text)
        elif suffix == ".json":
            data = json.loads(text)
        else:
            raise ValueError(f"unsupported config extension: {suffix!r}")
        if not isinstance(data, dict):
            raise ValueError("config file must contain a mapping at the top level")
        return cls.from_dict(data)
