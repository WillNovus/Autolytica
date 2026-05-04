# SQL Investigation Engine (DRGC Framework)

The SQL Investigation module is a multi-agent LangGraph pipeline that translates natural language queries into executable SQLite operations. It is built on the **Data Retrieval Generation Critic (DRGC)** pattern.

Because the `aml_cases` table contains complex nested JSON strings (e.g. `risk_factors`, `decision_path`), it requires sophisticated SQL capabilities (like `json_each()`) to query accurately.

---

## Agentic Architecture

The DRGC pipeline consists of four distinct agents, implemented as LangGraph nodes in `agents/`.

### 1. Planner (`planner.py`)
Takes the raw natural language question and breaks it down into a numbered list of logical steps. It does not write SQL. Its goal is to create a deterministic roadmap (e.g. "Step 1: Find all cases. Step 2: Filter where SAR filed is 1. Step 3: Count instances.").

### 2. Schema Linker (`schema_linker.py`)
Retrieves the database schema (via SQLAlchemy introspection) and "prunes" it. It identifies exactly which columns in the `aml_cases` table are relevant to the planner's steps. This prevents the LLM from getting distracted by unrelated schema data during generation.

### 3. Generator (`generator.py`)
The heavy lifter. Using the Planner's roadmap and the Schema Linker's pruned schema, it employs a Chain-of-Thought (CoT) prompting technique. It first reasons about how to construct the query, then outputs the final SQL query.
*Note: If dynamic few-shot examples are enabled, the generator also receives historically successful queries from ChromaDB to guide its syntax.*

### 4. Critic / Executor (`critic.py`)
Executes the generated SQL against the actual SQLite database. 
- **If successful**: Returns the data preview and marks the loop complete.
- **If it fails**: Catches the SQLAlchemy exception (e.g., "no such column", "syntax error"), classifies the error type, and routes the state back to the Generator with the exact error message. It will retry up to 3 times before failing gracefully.

---

## Support Tools (`tools/`)

### Semantic Cache (`cache.py`)
To prevent wasting LLM tokens on repeated queries, the pipeline hashes the incoming natural language query using a Gemini embedding model (`embeddings.py`).
- It checks the `diskcache` vector store.
- If a query with a Cosine Similarity ≥ 0.95 exists, it immediately short-circuits the entire graph and returns the cached SQL and results.
- Successful executions by the Critic are automatically cached.

### Few-Shot Vector Store (`vector_store.py`)
Uses ChromaDB to store verified, domain-specific SQL examples (e.g., how to write structuring queries using `GROUP BY`). The retriever pulls the top 3 most semantically similar examples relative to the user's question, providing the Generator with exact syntax templates to copy from.

---

## SAR Enrichment

This SQL architecture is not just for human investigation via the UI. When the AML pipeline flags a transaction as high-risk, the **SAR Enricher** (`../sar/enricher.py`) programmatically invokes the SQL engine to pull historical corroborating evidence (like corridor volume or past customer cases).
