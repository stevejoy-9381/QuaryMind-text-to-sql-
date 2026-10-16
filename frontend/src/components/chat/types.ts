export type StepStage =
  | 'Routing'
  | 'Retrieving'
  | 'Writing SQL'
  | 'Checking'
  | 'Running'
  | 'Fixing'
  | 'Explaining';

export interface ChatStep {
  id: string;
  step: string;
  message: string;
  timestamp?: string;
  sub_id?: string;
}

export interface ClarifyPayload {
  run_id: string;
  question: string;
  options: string[];
}

export interface RowsPayload {
  columns: string[];
  rows: Record<string, unknown>[];
  row_count: number;
}

export interface ChartPayload {
  chart_type?: string;
  kind?: string;
  x_key?: string;
  x?: string;
  y_keys?: string[];
  y?: string | string[];
  title?: string;
}

export interface ChatErrorPayload {
  code: string;
  message: string;
  hint: string;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  sql?: string;
  rows?: RowsPayload;
  chart?: ChartPayload;
  explanation?: string;
  steps: ChatStep[];
  activeStep?: string;
  clarify?: ClarifyPayload;
  error?: ChatErrorPayload;
  isStreaming?: boolean;
  rating?: 'up' | 'down' | null;
  createdAt: string;
}
