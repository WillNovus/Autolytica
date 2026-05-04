from typing import List, Dict, Any, Optional, Tuple
from langchain_community.utilities import SQLDatabase
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import SQLAlchemyError
from pathlib import Path
from loguru import logger
import sqlglot
import time

from autolytica.config import settings


class DatabaseManager:
    """SQLAlchemy-backed database manager — schema introspection and query execution."""

    def __init__(self, database_uri: Optional[str] = None):
        self.database_uri = database_uri or settings.database_uri
        self._ensure_path()
        self.db = SQLDatabase.from_uri(self.database_uri)
        self.engine = create_engine(self.database_uri)
        self.inspector = inspect(self.engine)
        logger.info(f"DatabaseManager connected: {self.database_uri}")

    def _ensure_path(self):
        if self.database_uri.startswith("sqlite:///"):
            p = Path(self.database_uri.replace("sqlite:///", ""))
            p.parent.mkdir(parents=True, exist_ok=True)
            if not p.exists():
                p.touch()

    # ── Schema inspection ──────────────────────────────────────────────────

    def get_all_table_names(self) -> List[str]:
        return self.db.get_usable_table_names()

    def get_schema_for_tables(self, table_names: List[str]) -> str:
        try:
            return self.db.get_table_info(table_names)
        except Exception as e:
            logger.error(f"Schema retrieval error: {e}")
            return ""

    def get_table_metadata(self, table_name: str) -> Dict[str, Any]:
        try:
            return {
                "name": table_name,
                "columns": self.inspector.get_columns(table_name),
                "primary_key": self.inspector.get_pk_constraint(table_name),
                "foreign_keys": self.inspector.get_foreign_keys(table_name),
                "indexes": self.inspector.get_indexes(table_name),
            }
        except Exception as e:
            logger.error(f"Metadata error for {table_name}: {e}")
            return {}

    # ── Query execution ────────────────────────────────────────────────────

    def validate_sql(self, sql: str) -> Tuple[bool, Optional[str]]:
        try:
            parsed = sqlglot.parse_one(sql, dialect="sqlite")
            return (True, None) if parsed else (False, "Failed to parse SQL")
        except Exception as e:
            return False, str(e)

    def execute_query(self, sql: str) -> Tuple[Any, Optional[str], Optional[float]]:
        start = time.time()
        try:
            is_valid, err = self.validate_sql(sql)
            if not is_valid:
                return None, f"Syntax error: {err}", None

            with self.engine.connect() as conn:
                result = conn.execute(text(sql))
                elapsed = (time.time() - start) * 1000
                if result.returns_rows:
                    return result.fetchall(), None, elapsed
                return f"Rows affected: {result.rowcount}", None, elapsed

        except SQLAlchemyError as e:
            elapsed = (time.time() - start) * 1000
            msg = str(e.orig) if hasattr(e, "orig") else str(e)
            logger.error(f"SQL execution error: {msg}")
            return None, msg, elapsed
        except Exception as e:
            elapsed = (time.time() - start) * 1000
            logger.error(f"Unexpected DB error: {e}")
            return None, str(e), elapsed

    def close(self):
        self.engine.dispose()
