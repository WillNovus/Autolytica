"""
Autolytica — AML-SQL Intelligence Layer
Entry point: initialises the database + vector store, then runs demo cases.
"""

import json
import datetime
from loguru import logger


def setup():
    """One-time setup: create DB schema and seed the SQL vector store."""
    from autolytica.db.schema import init_db
    from autolytica.sql.tools.vector_store import few_shot_retriever

    logger.info("=== Autolytica Setup ===")
    init_db()
    few_shot_retriever.seed_aml_examples()
    logger.info("Setup complete")


def demo_screen():
    """Demo: screen a single high-risk transaction (crypto + sanctions)."""
    from autolytica.graph import screen_transaction

    transaction = {
        "id": "TXN-DEMO-001",
        "amount": 95_000,
        "asset_type": "CRYPTO",
        "origin_country": "RU",
        "destination_country": "KY",
        "parties": ["narcotics_cartel_xyz", "shell_co_ltd"],
        "timestamp": datetime.datetime.now(),
        "crypto_details": {
            "mixer_used": True,
            "wallet_age_days": 3,
            "darknet_market": None,
        },
        "documents": ["invoice_001.pdf"],
    }
    customer = {
        "name": "offshore_minister_holdings",
        "account_age_days": 14,
        "transaction_history": [],
    }

    logger.info("\n=== Demo: AML Screening ===")
    result = screen_transaction(transaction, customer)

    print("\n" + "=" * 60)
    print("AML Screening Result")
    print("=" * 60)
    print(f"Risk Score   : {result['risk_score']}/100")
    print(f"Status       : {result.get('reporting_status', 'N/A')}")
    print(f"Case ID      : {result.get('case_id', 'N/A')}")
    print(f"Decision Path: {' → '.join(result.get('decision_path', []))}")
    if result.get("alerts"):
        print(f"Alerts       : {', '.join(set(result['alerts']))}")
    if result.get("risk_factors"):
        print(f"Risk Factors : {', '.join(set(result['risk_factors'][:8]))}")
    if result.get("db_record_id"):
        print(f"DB Record ID : {result['db_record_id']}")
    print("=" * 60)
    return result


def demo_query():
    """Demo: ask a natural language question about the AML cases database."""
    from autolytica.graph import query_cases

    question = "Show all transactions flagged for structuring in the last 30 days"
    logger.info(f"\n=== Demo: SQL Query — '{question}' ===")
    result = query_cases(question)

    print("\n" + "=" * 60)
    print("SQL Intelligence Result")
    print("=" * 60)
    if result.get("error"):
        print(f"Error: {result['error']}")
    else:
        print(f"SQL  : {result.get('sql_query', 'N/A')}")
        elapsed = result.get("execution_time_ms") or 0.0
        print(f"Time : {elapsed:.1f}ms")
        print(f"Cache: {'HIT' if result.get('cache_hit') else 'MISS'}")
        print(f"\nResult Preview:\n{result.get('result_preview', 'No results')}")
    print("=" * 60)
    return result


def main():
    setup()
    demo_screen()
    demo_query()


if __name__ == "__main__":
    main()
