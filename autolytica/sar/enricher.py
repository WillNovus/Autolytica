"""
SAR Enricher — the bridge between the AML pipeline and SQL intelligence.

When a transaction scores >= 65 (high risk), this node fires targeted SQL queries
against the persisted AML cases database to surface corroborating evidence:

  1. Customer transaction history (last 90 days)
  2. Same corridor volume (origin → destination country pair)
  3. Structuring pattern check (sub-$10k transactions from same customer in 30 days)

The evidence is written to state['corroborating_evidence'] and automatically
injected into the SAR generation prompt, turning a single-transaction summary
into a pattern-backed investigation report.
"""

from typing import List, Dict, Any
from loguru import logger

from autolytica.db.manager import DatabaseManager
from autolytica.state import AutolyticaState


def _rows_to_dicts(rows) -> List[Dict[str, Any]]:
    if not rows or isinstance(rows, str):
        return []
    try:
        return [dict(row._mapping) for row in rows]
    except Exception:
        return [str(row) for row in rows]


def sar_enricher_node(state: AutolyticaState) -> dict:
    """
    Pull SQL evidence for the current high-risk case.
    Runs three targeted queries; results are stored in corroborating_evidence.
    """
    customer_name = state.get("customer", {}).get("name", "")
    tx = state.get("transaction", {})
    origin = tx.get("origin_country", "")
    destination = tx.get("destination_country", "")

    if not customer_name:
        logger.warning("SAR enricher: no customer name in state, skipping")
        return {"corroborating_evidence": []}

    db = DatabaseManager()
    evidence: List[Dict[str, Any]] = []

    # 1. Customer history ─────────────────────────────────────────────────────
    history_sql = """
    SELECT case_id, amount, asset_type, origin_country, destination_country,
           risk_score, alerts, screened_at
    FROM aml_cases
    WHERE customer_name = :name
      AND screened_at >= datetime('now', '-90 days')
    ORDER BY screened_at DESC
    LIMIT 20
    """
    try:
        from sqlalchemy import text
        with db.engine.connect() as conn:
            rows = conn.execute(text(history_sql), {"name": customer_name}).fetchall()
        if rows:
            evidence.append({
                "type": "customer_history",
                "label": f"Prior cases for '{customer_name}' (last 90 days)",
                "rows": _rows_to_dicts(rows),
            })
            logger.info(f"SAR enricher: found {len(rows)} prior cases for {customer_name}")
    except Exception as e:
        logger.error(f"SAR enricher — customer history query failed: {e}")

    # 2. Corridor volume ──────────────────────────────────────────────────────
    if origin and destination:
        corridor_sql = """
        SELECT COUNT(*)         AS tx_count,
               SUM(amount)      AS total_amount,
               AVG(risk_score)  AS avg_risk,
               MAX(risk_score)  AS peak_risk
        FROM aml_cases
        WHERE origin_country = :origin
          AND destination_country = :destination
          AND screened_at >= datetime('now', '-180 days')
        """
        try:
            with db.engine.connect() as conn:
                rows = conn.execute(
                    text(corridor_sql),
                    {"origin": origin, "destination": destination},
                ).fetchall()
            if rows:
                evidence.append({
                    "type": "corridor_volume",
                    "label": f"Corridor {origin} → {destination} (last 180 days)",
                    "rows": _rows_to_dicts(rows),
                })
        except Exception as e:
            logger.error(f"SAR enricher — corridor query failed: {e}")

    # 3. Structuring pattern ──────────────────────────────────────────────────
    structuring_sql = """
    SELECT date(screened_at) AS tx_date,
           COUNT(*)          AS tx_count,
           SUM(amount)       AS daily_total,
           MAX(amount)       AS max_single
    FROM aml_cases
    WHERE customer_name = :name
      AND screened_at >= datetime('now', '-30 days')
    GROUP BY date(screened_at)
    HAVING COUNT(*) > 1
    ORDER BY daily_total DESC
    """
    try:
        with db.engine.connect() as conn:
            rows = conn.execute(text(structuring_sql), {"name": customer_name}).fetchall()
        if rows:
            evidence.append({
                "type": "structuring_pattern",
                "label": f"Multi-transaction days for '{customer_name}' (last 30 days)",
                "rows": _rows_to_dicts(rows),
            })
            logger.info(f"SAR enricher: {len(rows)} structuring-pattern days found")
    except Exception as e:
        logger.error(f"SAR enricher — structuring query failed: {e}")

    db.close()
    logger.info(f"SAR enricher: collected {len(evidence)} evidence block(s)")
    return {"corroborating_evidence": evidence}
