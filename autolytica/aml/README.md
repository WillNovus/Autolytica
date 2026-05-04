# AML Analysis Pipeline

The AML (Anti-Money Laundering) module is responsible for analyzing transactions, identifying typologies, scoring risk, and deciding whether a transaction requires human review or a Suspicious Activity Report (SAR). 

This pipeline is implemented as a series of **LangGraph** nodes that mutate the shared `AutolyticaState` dictionary.

---

## Pipeline Flow

Every transaction enters the `initial_screening` node and then branches conditionally depending on the transaction properties. 

### Conditional Routing (`routing.py`)

1. **Crypto Check**: If `asset_type == "CRYPTO"`, the transaction is routed through `crypto_analysis`.
2. **Geographic Check**: If `amount > 100000`, it routes through `geo_analysis`.
3. **Behavior Check**: If `account_age_days < 7`, it routes through `enhanced_due_diligence` (EDD).
4. **Standard Path**: All other paths inevitably run through `document_analysis` and `behavior_analysis`.
5. **Universal Checks**: Every single transaction routes through `pep_screening` and `sanctions_screening`.

### Node Breakdown (`nodes.py`)

| Node | Purpose | Method |
|------|---------|--------|
| **`document_analysis`** | Detects trade-based laundering | LLM extracts specific alert codes (e.g. `INVOICE_MISMATCH`, `SHELL_COMPANY`) from textual document lists. |
| **`geographic_risk_assessment`** | Checks origins/destinations | Hard-coded lists checking for High-Risk countries (e.g. `RU`, `KP`) or Tax Havens (e.g. `KY`, `VG`). |
| **`behavioral_analysis`** | Identifies local transaction patterns | Scans customer history (in-memory) for structuring (multiple sub-10k transactions) or uniform amounts. |
| **`crypto_risk_analysis`** | Identifies on-chain risks | Flags usage of crypto mixers or connections to known Darknet markets. |
| **`sanctions_screening`** | OFAC / Sanctions hits | Matches entities against a watchlist blocklist. |
| **`pep_screening`** | Politically Exposed Persons | Simple string matching for roles (`gov`, `minister`) in the customer's name. |
| **`enhanced_due_diligence`** | Deep-dive LLM review | A targeted prompt asking the LLM to synthesize disparate risk factors into unified compound indicator codes. |

### Scoring & Decisions

The **`risk_scoring`** node applies a weighted sum to all collected alerts, capped at 100:
- Sanctions hit: +40
- PEP status: +35
- Crypto risk (e.g. mixer): +25
- Geographic risk: +20
- Document risk: +15
- Behavioral alert: +10

**Outcomes**:
- **SAR_FILED**: If the score is ≥ 65, or if there is *any* sanctions hit. Generates a case ID.
- **PENDING_REVIEW**: If the score is < 65. Assigned a 24-hour review deadline.

### Persistence

The terminal node of this pipeline is **`persist_to_db`**.
It takes the complete, finalized `AutolyticaState` and executes a hard-coded `INSERT OR REPLACE` into the local SQLite database (`data/aml.db`). This makes the transaction immediately available to the SQL investigation layer.
