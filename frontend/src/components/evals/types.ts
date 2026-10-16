export interface RunSummary {
  execution_accuracy: number;
  baseline_accuracy: number;
  avg_latency_ms: number;
  avg_cost_usd: number;
  previous_run?: {
    execution_accuracy: number;
    baseline_accuracy: number;
    avg_latency_ms: number;
    avg_cost_usd: number;
  };
}

export interface AblationData {
  baseline: number;
  agent_full: number;
  agent_no_retries: number;
  agent_no_retrieval: number;
}

export type FailureType =
  | 'none'
  | 'wrong table'
  | 'wrong join'
  | 'wrong filter'
  | 'bad aggregation'
  | 'timeout'
  | 'refused';

export interface FailureItem {
  type: FailureType | string;
  count: number;
}

export interface EvalQuestion {
  id: number;
  question: string;
  expected_status: 'pass' | 'fail';
  actual_status: 'pass' | 'fail';
  is_correct: boolean;
  generated_sql: string;
  expected_sql: string;
  error_type: FailureType | string;
  error_message?: string | null;
  latency_ms: number;
  cost_usd: number;
}

export interface EvalRunData {
  run_id: string;
  run_date: string;
  model_name: string;
  total_questions: number;
  passed_questions: number;
  failed_questions: number;
  summary: RunSummary;
  ablation: AblationData;
  failure_breakdown: FailureItem[];
  questions: EvalQuestion[];
}
