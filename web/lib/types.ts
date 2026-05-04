export interface EvidenceBlock {
  type: string;
  label: string;
  rows: Record<string, unknown>[];
}

export interface ScreenResult {
  risk_score: number;
  reporting_status: string | null;
  case_id: string | null;
  db_record_id: number | null;
  decision_path: string[];
  alerts: string[];
  risk_factors: string[];
  corroborating_evidence: EvidenceBlock[];
}

export interface QueryResult {
  sql_query: string;
  plan: string;
  results: Record<string, unknown>[];
  execution_time_ms: number;
  cache_hit: boolean;
  iterations: number;
  relevant_tables: string[];
  error: string | null;
}

export interface FullResult extends ScreenResult {
  sql_query: string | null;
  plan: string | null;
  results: Record<string, unknown>[];
  execution_time_ms: number;
  cache_hit: boolean;
  iterations: number;
}

export interface HistoryCase {
  case_id: string;
  customer_name: string;
  amount: number;
  asset_type: string;
  origin_country: string;
  destination_country: string;
  risk_score: number;
  reporting_status: string;
  pep_status: number;
  sar_filed: number;
  screened_at: string;
}

export interface HistoryStats {
  total: number;
  sar_count: number;
  high_risk: number;
  avg_risk: number;
}
