from pathlib import Path
from sqlalchemy import create_engine, text
from loguru import logger

from autolytica.config import settings


_SCHEMA = """
CREATE TABLE IF NOT EXISTS aml_cases (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id                 TEXT UNIQUE,
    screened_at             TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    -- Transaction
    transaction_id          TEXT,
    amount                  REAL,
    asset_type              TEXT,
    origin_country          TEXT,
    destination_country     TEXT,
    intermediate_countries  TEXT,   -- JSON array
    parties                 TEXT,   -- JSON array

    -- Customer
    customer_name           TEXT,
    customer_account_age_days INTEGER,

    -- AML results
    risk_score              INTEGER,
    decision_path           TEXT,   -- JSON array
    alerts                  TEXT,   -- JSON array
    risk_factors            TEXT,   -- JSON array
    sanction_hits           TEXT,   -- JSON array
    pep_status              INTEGER,  -- 0/1
    reporting_status        TEXT,
    sar_filed               INTEGER,  -- 0/1

    -- Raw LLM output (audit trail)
    llm_analysis            TEXT    -- JSON object
);
"""


def init_db():
    """Create the AML cases table if it doesn't exist."""
    db_path = settings.database_uri.replace("sqlite:///", "")
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    engine = create_engine(settings.database_uri)
    with engine.connect() as conn:
        conn.execute(text(_SCHEMA))
        conn.commit()
    engine.dispose()
    logger.info("AML database schema initialized")
