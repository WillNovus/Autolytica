# Autolytica

**AML-SQL Intelligence Layer** — a unified LangGraph application that combines Anti-Money Laundering transaction screening with natural language SQL investigation into a single, coherent intelligence pipeline.

---

## What It Does

Traditional AML tooling has two separate problems: *screening* (does this transaction look suspicious?) and *investigation* (what else do we know about this entity or pattern?). Autolytica solves both in one system.

Every transaction screened by the AML pipeline is automatically persisted to a local database. That database is immediately queryable in plain English — *"show me all structuring patterns from high-risk corridors this month"* — without writing a single line of SQL. When a transaction scores high enough to file a Suspicious Activity Report, the system automatically pulls corroborating evidence from prior cases and injects it into the SAR before it is finalised.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        AUTOLYTICA GRAPH                             │
│                    (LangGraph, unified state)                       │
├─────────────────────────┬───────────────────────────────────────────┤
│      AML PIPELINE       │           SQL INTELLIGENCE                │
│                         │         (DRGC Framework)                  │
│  initial_screening      │                                           │
│       │                 │   sql_check_cache                         │
│  ┌────▼─────────┐       │        │  (cache hit → END)              │
│  │ crypto /     │       │   sql_planner                             │
│  │ geo /        │       │        │                                  │
│  │ standard     │       │   sql_retrieve_few_shot                   │
│  └────┬─────────┘       │        │                                  │
│       │                 │   sql_schema_linker                       │
│  document_check         │        │                                  │
│  behavior_check         │   sql_generator                           │
│  sanctions_check        │        │                                  │
│  pep_check              │   sql_executor ──error──► sql_reflector   │
│  edd                    │        │  (≤3 retries)        │           │
│  score_risk             │        └──────────────────────┘           │
│  generate_sar /         │        │  (success)                       │
│  human_review           │   sql_cache_result                        │
│       │                 │                                           │
├───────▼─────────────────┴───────────────────────────────────────────┤
│                     BRIDGE & ENRICHMENT                             │
│                                                                     │
│   persist_to_db  ──(risk ≥ 65)──►  sar_enricher  ──►  finalize_sar │
│                  ──(mode=full) ──►  SQL pipeline                    │
│                  ──(mode=screen)──► END                             │
└─────────────────────────────────────────────────────────────────────┘
```

The entire system is a **single compiled LangGraph** with a flat, shared `AutolyticaState` TypedDict. All 24 nodes — AML risk analysis, SAR generation, SQL query planning, execution, and self-correction — read from and write to the same state object.

---

## Three Modes

| Mode | Input | What Runs |
|------|-------|-----------|
| `screen` | Transaction + customer | Full AML pipeline → persist → SAR enrichment if risk ≥ 65 |
| `query` | Natural language question | DRGC SQL pipeline against the `aml_cases` database |
| `full` | Transaction + customer + optional question | Both pipelines in one graph execution |

---

## Project Structure

```
autolytica/
├── .env                        API keys
├── pyproject.toml              Dependencies (uv)
├── main.py                     CLI entry point + demo
├── ui.py                       Gradio web interface
│
└── autolytica/                 Main package
    ├── config.py               Pydantic settings (reads .env)
    ├── llm.py                  DeepSeek LLM factory (get_llm / get_fast_llm)
    ├── state.py                AutolyticaState — unified TypedDict
    ├── graph.py                Main LangGraph + public API functions
    │
    ├── aml/
    │   ├── nodes.py            All 11 AML pipeline nodes + persist_to_db
    │   └── routing.py          Conditional routing functions
    │
    ├── db/
    │   ├── manager.py          DatabaseManager — schema introspection + SQL execution
    │   ├── schema.py           SQLite aml_cases table initialisation
    │   └── seeds.py            10 AML-domain few-shot SQL examples
    │
    ├── sql/
    │   ├── agents/
    │   │   ├── planner.py      Decompose question into logical steps
    │   │   ├── schema_linker.py  Select relevant tables (schema pruning)
    │   │   ├── generator.py    Chain-of-Thought SQL generation
    │   │   └── critic.py       Execute SQL + self-correct on failure
    │   ├── tools/
    │   │   ├── embeddings.py   Shared Gemini embedding singleton
    │   │   ├── cache.py        Disk-backed semantic query cache
    │   │   └── vector_store.py ChromaDB few-shot example retriever
    │   └── graph.py            SQL pipeline utility nodes
    │
    └── sar/
        └── enricher.py         Pull corroborating SQL evidence for SARs
```

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Orchestration | LangGraph |
| LLM | DeepSeek-V3 (`deepseek-chat`) via OpenAI-compatible API |
| Embeddings | Gemini (`gemini-embedding-001`, 3072-dim) |
| Vector store | ChromaDB |
| Semantic cache | diskcache + cosine similarity |
| Database | SQLite via SQLAlchemy |
| SQL validation | sqlglot |
| Config | pydantic-settings |
| Logging | loguru |
| UI | Gradio |

---

## Setup

### Prerequisites

- Python 3.11+
- [uv](https://docs.astral.sh/uv/) package manager

### 1. Clone and install

```bash
git clone <repo-url>
cd autolytica
uv sync
```

### 2. Configure API keys

Edit `.env`:

```env
DEEPSEEK_API_KEY='your-deepseek-key'
GEMINI_API_KEY='your-gemini-key'
```

- **DeepSeek key** — get one at [platform.deepseek.com](https://platform.deepseek.com)
- **Gemini key** — get one at [aistudio.google.com](https://aistudio.google.com) → **Get API key**

### 3. Run

**Web UI (recommended):**
```bash
uv run python ui.py
```
Opens at `http://localhost:7860`

**CLI demo:**
```bash
uv run python main.py
```
Runs setup, screens a synthetic high-risk transaction, then executes a sample SQL query.

---

## AML Pipeline

The pipeline screens each transaction through up to 11 nodes depending on its type and risk profile.

### Transaction Routing

| Condition | Path |
|-----------|------|
| `asset_type == CRYPTO` | → `crypto_analysis` |
| `amount > $100,000` | → `geo_analysis` |
| `account_age_days < 7` | → `enhanced_due_diligence` |
| All others | → `document_check` |

### Risk Scoring (weighted, capped at 100)

| Factor | Weight |
|--------|--------|
| Sanctions hit | +40 per entity |
| PEP status | +35 |
| Crypto risk factors | +25 each |
| High-risk jurisdiction | +20 each |
| Document risk codes | +15 each |
| Behavioural alerts | +10 each |

### Routing Outcomes

| Score | Outcome |
|-------|---------|
| Sanctions hit (any score) | `SAR_FILED` immediately |
| ≥ 65 | `SAR_FILED` |
| < 65 | `PENDING_REVIEW` |

### Risk Signals Detected

**Geographic:** Iran, North Korea, Syria, Cuba, Myanmar, Russia (high-risk); Cayman Islands, BVI, Bermuda, Panama, Malta, UAE (tax havens)

**Behavioural:** structuring patterns (>3 sub-$10k transactions in 24h), uniform transaction amounts

**Crypto:** mixer/tumbler usage, darknet market connections, wallets aged under 7 days

**Document:** invoice mismatch, phantom shipment, prohibited goods, shell company indicators, trade-based laundering

**Entity:** sanctions list screening, PEP (Politically Exposed Person) database check

---

## SQL Intelligence — DRGC Pipeline

Converts natural language questions into executed SQL through four sequential agents.

### Pipeline Steps

```
Question
   │
   ├─► Cache check (cosine similarity ≥ 0.95 → return instantly)
   │
   ▼
1. Planner        — Decompose question into numbered logical steps (no SQL yet)
2. Schema Linker  — Select only relevant tables from the schema (reduces context)
3. Generator      — Chain-of-Thought: explain approach, then write SQL
4. Critic         — Execute against SQLite; on failure classify error + rewrite
                    (up to 3 self-correction attempts)
   │
   └─► Cache successful result for future reuse
```

### Few-Shot Examples

ChromaDB is pre-seeded with 10 AML-domain SQL patterns covering:

- Structuring detection (multi-transaction days)
- PEP + SAR intersection queries
- High-risk jurisdiction volume analysis
- Sanctions hit filtering
- Corridor analysis (origin → destination flows)
- Customer history lookups
- Review queue prioritisation

New examples are added automatically when the store is empty on startup.

### Semantic Cache

Successful query results are stored by embedding vector. Questions with cosine similarity ≥ 0.95 to a cached question return the stored result immediately, bypassing all three LLM calls. The cache persists across sessions at `./data/cache/`.

---

## SAR Enrichment

When a transaction scores ≥ 65, the `sar_enricher` node fires three targeted SQL queries against the persisted database before the SAR is finalised:

1. **Customer history** — all prior cases for this customer in the last 90 days
2. **Corridor volume** — aggregate flow on this origin→destination pair in the last 180 days
3. **Structuring pattern** — days where this customer had multiple transactions in the last 30 days

The results are stored in `state["corroborating_evidence"]` and formatted into the SAR's `llm_analysis` block. A SAR on a repeat offender includes pattern evidence; a SAR on a first occurrence does not.

---

## Database Schema

All screened transactions are written to `./data/aml.db` (SQLite):

```sql
CREATE TABLE aml_cases (
    id                        INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id                   TEXT UNIQUE,
    screened_at               TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    -- Transaction
    transaction_id            TEXT,
    amount                    REAL,
    asset_type                TEXT,
    origin_country            TEXT,
    destination_country       TEXT,
    intermediate_countries    TEXT,   -- JSON array
    parties                   TEXT,   -- JSON array

    -- Customer
    customer_name             TEXT,
    customer_account_age_days INTEGER,

    -- AML results
    risk_score                INTEGER,
    decision_path             TEXT,   -- JSON array
    alerts                    TEXT,   -- JSON array
    risk_factors              TEXT,   -- JSON array
    sanction_hits             TEXT,   -- JSON array
    pep_status                INTEGER,
    reporting_status          TEXT,
    sar_filed                 INTEGER,
    llm_analysis              TEXT    -- JSON object (audit trail)
);
```

---

## Gradio UI

Start with `uv run python ui.py` → `http://localhost:7860`

### Tab 1 — Screen Transaction

Two-column layout. Fill in the transaction and customer form on the left; results render on the right in real time:

- Colour-coded risk score gauge (green / amber / red)
- Decision path breadcrumbs
- Alert and risk factor tag clouds
- SAR status badge with case ID and database record number
- Corroborating evidence blocks (populated for high-risk cases)

Two demo loaders pre-fill a high-risk crypto scenario and a clean standard transaction.

### Tab 2 — SQL Investigation

Natural language question input with 9 example queries. Returns:

- Syntax-highlighted generated SQL
- The planner's logical reasoning steps
- Executed results as a sortable DataFrame
- Metadata: execution time, cache hit/miss, iteration count, tables used

### Tab 3 — Full Analysis

Runs both pipelines in a single graph execution. Screen a transaction and ask an investigative question simultaneously. Results from the AML screen are visible to the SQL query within the same run.

### Tab 4 — Case History

Auto-loads all persisted cases from the database on startup. Summary stats (total cases, SARs filed, high-risk count, average risk score) with a refreshable full-table view.

---

## Configuration Reference

All settings are controlled via `.env` and can be overridden with environment variables.

| Variable | Default | Description |
|----------|---------|-------------|
| `DEEPSEEK_API_KEY` | — | Required. DeepSeek API key |
| `GEMINI_API_KEY` | — | Required. Google Gemini API key |
| `DEEPSEEK_MODEL` | `deepseek-chat` | LLM model for all agents |
| `DEEPSEEK_MODEL_FAST` | `deepseek-chat` | LLM model for lightweight tasks |
| `DEEPSEEK_TEMPERATURE` | `0.0` | LLM temperature (0 = deterministic) |
| `DATABASE_URI` | `sqlite:///./data/aml.db` | SQLAlchemy database URI |
| `EMBEDDING_MODEL` | `models/gemini-embedding-001` | Gemini embedding model |
| `VECTOR_STORE_PATH` | `./data/vector_store` | ChromaDB persistence path |
| `CHROMA_COLLECTION_NAME` | `aml_sql_examples` | ChromaDB collection name |
| `ENABLE_SEMANTIC_CACHE` | `true` | Toggle semantic query cache |
| `CACHE_SIMILARITY_THRESHOLD` | `0.95` | Cosine similarity threshold for cache hits |
| `CACHE_DIR` | `./data/cache` | Disk cache directory |
| `MAX_ITERATIONS` | `3` | Max SQL self-correction attempts |
| `ENABLE_SELF_CORRECTION` | `true` | Toggle SQL error correction loop |
| `ENABLE_DYNAMIC_FEW_SHOT` | `true` | Toggle ChromaDB few-shot retrieval |
| `FEW_SHOT_EXAMPLES_COUNT` | `3` | Number of examples injected per query |
| `HIGH_RISK_SCORE_THRESHOLD` | `65` | Score above which SAR is filed |

---

## Public API

Import and call directly without the UI:

```python
from autolytica.graph import screen_transaction, query_cases, full_analysis

# Screen a transaction
result = screen_transaction(transaction_dict, customer_dict)
print(result["risk_score"])        # 0–100
print(result["reporting_status"]) # "SAR_FILED" | "PENDING_REVIEW"
print(result["case_id"])

# Ask a question about case history
result = query_cases("Which customers have the highest average risk scores?")
print(result["sql_query"])
print(result["result_preview"])

# Both in one call
result = full_analysis(
    transaction_dict,
    customer_dict,
    question="Show all prior transactions for this customer"
)
```

### Transaction dict shape

```python
{
    "id": "TXN-001",
    "amount": 95000,
    "asset_type": "CRYPTO",          # or "FIAT", "SECURITIES", "REAL_ESTATE"
    "origin_country": "RU",
    "destination_country": "KY",
    "parties": ["entity_a", "entity_b"],
    "timestamp": datetime.datetime.now(),
    "documents": ["invoice.pdf"],
    # CRYPTO only:
    "crypto_details": {
        "mixer_used": True,
        "wallet_age_days": 3,
        "darknet_market": None,
    }
}
```

### Customer dict shape

```python
{
    "name": "entity_name",
    "account_age_days": 14,
    "transaction_history": [],       # list of prior transaction dicts
}
```

---

## Data Flow Summary

```
Transaction Input
      │
      ▼
AML Pipeline (11 nodes, LangGraph)
      │  risk scoring, SAR decision
      ▼
persist_to_db  ──────────────────────────────────► aml_cases (SQLite)
      │                                                  │
      │  risk ≥ 65                                       │
      ▼                                                  │
sar_enricher ◄── SQL queries (customer history, ────────┘
      │           corridor volume, structuring)
      ▼
finalize_sar  (SAR with pattern evidence)
      │
      │  mode = full
      ▼
SQL DRGC Pipeline ◄──── aml_cases schema
      │  (Planner → Schema Linker → Generator → Critic)
      ▼
Natural language answer + executed results
```

---

## Licence

MIT
