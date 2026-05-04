"""
AML-domain few-shot SQL examples for ChromaDB.
These teach the SQL agent the schema and typical AML investigation patterns.
"""

AML_SQL_EXAMPLES = [
    {
        "question": "Show all transactions flagged for structuring in the last 30 days",
        "sql": """SELECT case_id, customer_name, amount, risk_score, screened_at
FROM aml_cases
WHERE alerts LIKE '%STRUCTURING_PATTERN%'
  AND screened_at >= datetime('now', '-30 days')
ORDER BY screened_at DESC""",
        "explanation": "Filter by structuring alert within a rolling 30-day window",
        "complexity": "simple",
    },
    {
        "question": "Which customers have the highest average risk scores across multiple cases?",
        "sql": """SELECT customer_name,
       COUNT(*)         AS case_count,
       AVG(risk_score)  AS avg_risk,
       MAX(risk_score)  AS peak_risk,
       SUM(amount)      AS total_volume
FROM aml_cases
GROUP BY customer_name
HAVING COUNT(*) > 1
ORDER BY avg_risk DESC
LIMIT 20""",
        "explanation": "Aggregate by customer to surface repeat high-risk entities",
        "complexity": "medium",
    },
    {
        "question": "Show all SAR-filed cases involving PEP customers",
        "sql": """SELECT case_id, customer_name, amount, origin_country, destination_country,
       risk_score, screened_at
FROM aml_cases
WHERE sar_filed = 1
  AND pep_status = 1
ORDER BY risk_score DESC""",
        "explanation": "Intersect SAR filings with PEP status for high-priority review",
        "complexity": "simple",
    },
    {
        "question": "What is the transaction volume from high-risk countries this month?",
        "sql": """SELECT origin_country,
       COUNT(*)         AS tx_count,
       SUM(amount)      AS total_amount,
       AVG(risk_score)  AS avg_risk
FROM aml_cases
WHERE (origin_country IN ('IR','KP','SY','CU','MM','RU')
    OR destination_country IN ('IR','KP','SY','CU','MM','RU'))
  AND screened_at >= datetime('now', 'start of month')
GROUP BY origin_country
ORDER BY total_amount DESC""",
        "explanation": "Volume analysis from sanctioned/high-risk jurisdictions, current month",
        "complexity": "medium",
    },
    {
        "question": "Find customers with multiple transactions in a single day totalling over $10,000",
        "sql": """SELECT customer_name,
       date(screened_at) AS tx_date,
       COUNT(*)          AS tx_count,
       SUM(amount)       AS daily_total
FROM aml_cases
GROUP BY customer_name, date(screened_at)
HAVING SUM(amount) > 10000
   AND COUNT(*) > 1
ORDER BY daily_total DESC""",
        "explanation": "Detect structuring: multiple sub-threshold transactions aggregating past $10k",
        "complexity": "complex",
    },
    {
        "question": "Show all crypto transactions with sanctions hits in the last 90 days",
        "sql": """SELECT case_id, customer_name, amount, sanction_hits, risk_score, screened_at
FROM aml_cases
WHERE asset_type = 'CRYPTO'
  AND sanction_hits NOT IN ('[]', '')
  AND sanction_hits IS NOT NULL
  AND screened_at >= datetime('now', '-90 days')
ORDER BY risk_score DESC""",
        "explanation": "Crypto-specific sanctions screening results",
        "complexity": "medium",
    },
    {
        "question": "What are the top origin-to-destination corridors for high-risk transactions?",
        "sql": """SELECT origin_country,
       destination_country,
       COUNT(*)         AS tx_count,
       AVG(risk_score)  AS avg_risk,
       SUM(amount)      AS total_amount
FROM aml_cases
WHERE risk_score >= 65
GROUP BY origin_country, destination_country
ORDER BY tx_count DESC
LIMIT 15""",
        "explanation": "Geographic corridor analysis for high-risk money flows",
        "complexity": "medium",
    },
    {
        "question": "Show cases pending human review ordered by risk score",
        "sql": """SELECT case_id, customer_name, amount, risk_score, reporting_status, screened_at
FROM aml_cases
WHERE reporting_status = 'PENDING_REVIEW'
ORDER BY risk_score DESC, screened_at ASC""",
        "explanation": "Human review queue sorted by priority (highest risk first, oldest first)",
        "complexity": "simple",
    },
    {
        "question": "How many cases were filed as SARs versus sent for human review last week?",
        "sql": """SELECT reporting_status,
       COUNT(*) AS case_count,
       AVG(risk_score) AS avg_risk_score
FROM aml_cases
WHERE screened_at >= datetime('now', '-7 days')
GROUP BY reporting_status""",
        "explanation": "Weekly disposition breakdown: SAR filed vs human review vs other",
        "complexity": "simple",
    },
    {
        "question": "Show all prior transactions for a given customer in the last 90 days",
        "sql": """SELECT case_id, amount, asset_type, origin_country, destination_country,
       risk_score, alerts, screened_at
FROM aml_cases
WHERE customer_name = :customer_name
  AND screened_at >= datetime('now', '-90 days')
ORDER BY screened_at DESC""",
        "explanation": "Customer history lookup — used by SAR enricher for corroborating evidence",
        "complexity": "simple",
    },
]
