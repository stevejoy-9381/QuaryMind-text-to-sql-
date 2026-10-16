export type ChartKind = 'line' | 'bar' | 'pie' | 'scatter';

export interface ChartSpec {
  kind: ChartKind;
  x: string;
  y: string | string[];
  title?: string;
  xLabel?: string;
  yLabel?: string;
}

export interface AgentStepTraceItem {
  id?: string;
  step: string;
  message: string;
  durationMs?: number;
  durationFormatted?: string;
  repairNote?: string;
  status?: 'completed' | 'active' | 'failed';
  timestamp?: string;
}

export interface AnswerResultData {
  explanation: string;
  assumptions?: string[];
  sql: string;
  columns: string[];
  rows: Record<string, unknown>[];
  totalRowCount?: number;
  isTruncated?: boolean;
  chartSpec?: ChartSpec;
  steps: AgentStepTraceItem[];
  messageId?: string;
  conversationId?: string;
  question?: string;
}
