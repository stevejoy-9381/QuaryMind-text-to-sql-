import React, { useState } from 'react';
import { Navigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Cell,
} from 'recharts';
import { useAuth } from '../../lib/auth';
import { apiGet } from '../../lib/api';
import { Badge } from '../../components/ui/Badge';

export interface RunMetricItem {
  id: number;
  conversation_id: string;
  question: string;
  route_type: string;
  latency_ms: number;
  tokens: number;
  cost_usd: number;
  status: string;
  repairs_count: number;
  error_code?: string | null;
  created_at: string;
  trace_url: string;
}

export interface ErrorCodeItem {
  error_code: string;
  description: string;
  count: number;
  percentage: number;
  sample_trace_url: string;
}

export interface DayMetricItem {
  date: string;
  questions_count: number;
  error_count: number;
}

export interface RouteLatencyItem {
  route_type: string;
  avg_latency_ms: number;
  p95_latency_ms: number;
  count: number;
}

export interface RepairsDistributionItem {
  repairs: string;
  count: number;
}

export interface OpsMetricsSummary {
  questions_asked: number;
  success_rate: number;
  p50_latency_ms: number;
  p95_latency_ms: number;
  tokens_used: number;
  estimated_cost_usd: number;
}

export interface OpsMetricsResponse {
  time_range: string;
  langfuse_connected: boolean;
  warning_message?: string | null;
  summary: OpsMetricsSummary;
  questions_per_day: DayMetricItem[];
  latency_by_route: RouteLatencyItem[];
  repairs_distribution: RepairsDistributionItem[];
  slowest_runs: RunMetricItem[];
  most_expensive_runs: RunMetricItem[];
  common_errors: ErrorCodeItem[];
}

const ROUTE_COLORS: Record<string, string> = {
  sql_db: '#2d7a5b', // Mint deep
  semantic_cache: '#d48b38', // Caramel
  rag_clarify: '#8b6fb5', // Lilac
  security_guard: '#d9534f', // Rose
};

/**
 * /app/ops:
 * 1. Butter header with date range pills (24h, 7d, 30d, all).
 * 2. Cards: questions asked, success rate, p50 and p95 latency, tokens used, estimated cost.
 * 3. Charts: questions per day (line), latency by route type (bar), repairs per run distribution (bar).
 * 4. Tables: slowest 10 runs, most expensive 10 runs, most common error codes; each row links to the Langfuse trace.
 * 5. Data comes from the app database plus Langfuse; if Langfuse is unreachable, show a warning and still render DB metrics.
 *
 * DO NOT: show data to non-admins.
 * ACCEPTANCE: numbers match a manual SQL count on the messages table.
 */
export const Ops: React.FC = () => {
  const { user } = useAuth();
  const [range, setRange] = useState<'24h' | '7d' | '30d' | 'all'>('7d');

  // WHY: Non-admins must never access operations or telemetry traces
  if (!user || user.role !== 'admin') {
    return <Navigate to="/app" replace />;
  }

  const { data, isLoading, isError } = useQuery<OpsMetricsResponse>({
    queryKey: ['ops-metrics', range],
    queryFn: async () => {
      return apiGet<OpsMetricsResponse>(`/ops/metrics?range=${range}`);
    },
    refetchInterval: 30000,
  });

  return (
    <div className="space-y-8 max-w-7xl mx-auto pb-16">
      {/* 1. Butter Header Panel with Date Range Pills */}
      <section className="bg-butter/50 dark:bg-butter/20 border border-warning/30 rounded-3xl p-6 sm:p-8 flex flex-col md:flex-row md:items-center justify-between gap-6 shadow-soft">
        <div className="space-y-2">
          <div className="flex items-center gap-2">
            <span className="w-2.5 h-2.5 rounded-full bg-warning animate-pulse" />
            <span className="text-xs font-mono uppercase tracking-wider text-warning font-semibold">
              Telemetry & Operations
            </span>
          </div>
          <h1 className="font-heading text-3xl sm:text-4xl text-moss-ink tracking-tight">
            Operational Health & Traces
          </h1>
          <p className="text-xs sm:text-sm font-sans text-moss-soft max-w-xl leading-relaxed">
            Real-time inference costs, end-to-end latency distributions, route telemetry,
            and execution trace links compiled directly from application database runs.
          </p>
        </div>

        {/* Date Range Selectable Pills */}
        <div className="flex-shrink-0 flex items-center gap-1.5 p-1 rounded-full bg-paper/90 border border-line shadow-soft">
          {(['24h', '7d', '30d', 'all'] as const).map((r) => (
            <button
              key={r}
              type="button"
              onClick={() => setRange(r)}
              className={`px-3.5 py-1.5 rounded-full text-xs font-mono font-medium transition-all ${
                range === r
                  ? 'bg-moss-ink text-oat shadow-soft font-bold'
                  : 'text-moss-soft hover:text-moss-ink hover:bg-oat'
              }`}
            >
              {r.toUpperCase()}
            </button>
          ))}
        </div>
      </section>

      {/* 5. Langfuse Warning Banner (if unreachable or unconfigured) */}
      {data && !data.langfuse_connected && (
        <div
          role="alert"
          className="p-4 rounded-card bg-butter/40 border border-warning/40 shadow-soft flex items-start gap-3.5 text-xs font-sans text-moss-ink"
        >
          <span className="text-lg flex-shrink-0 leading-none">⚠️</span>
          <div className="space-y-1">
            <p className="font-semibold text-warning">
              Observability Service Notice: Langfuse Unreachable
            </p>
            <p className="text-moss-soft leading-relaxed">
              {data.warning_message ||
                'Langfuse tracing service is currently unconfigured or unreachable. Operational metrics and run traces are being loaded directly from PostgreSQL application database messages.'}
            </p>
          </div>
        </div>
      )}

      {/* Loading state skeleton */}
      {isLoading && (
        <div className="p-12 text-center text-moss-soft font-sans text-sm animate-pulse">
          Compiling operational metrics from PostgreSQL messages table...
        </div>
      )}

      {/* 2. Top Row of Cards */}
      {data && (
        <>
          <section className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 sm:gap-4">
            {/* Questions Asked */}
            <div className="p-4 sm:p-5 rounded-card bg-paper border border-line shadow-soft">
              <span className="text-[11px] font-mono uppercase text-moss-soft tracking-wider block">
                Questions Asked
              </span>
              <span className="text-2xl sm:text-3xl font-serif text-moss-ink font-bold mt-2 block">
                {data.summary.questions_asked}
              </span>
              <span className="text-[10px] font-sans text-moss-soft mt-1 block">
                Window: {range.toUpperCase()}
              </span>
            </div>

            {/* Success Rate */}
            <div className="p-4 sm:p-5 rounded-card bg-paper border border-line shadow-soft">
              <span className="text-[11px] font-mono uppercase text-moss-soft tracking-wider block">
                Success Rate
              </span>
              <span className="text-2xl sm:text-3xl font-serif text-moss-ink font-bold mt-2 block">
                {data.summary.success_rate}%
              </span>
              <span className="text-[10px] font-sans text-mint-deep font-medium mt-1 block">
                Completed runs
              </span>
            </div>

            {/* p50 Latency */}
            <div className="p-4 sm:p-5 rounded-card bg-paper border border-line shadow-soft">
              <span className="text-[11px] font-mono uppercase text-moss-soft tracking-wider block">
                p50 Latency
              </span>
              <div className="mt-2 flex items-baseline gap-1">
                <span className="text-2xl sm:text-3xl font-serif text-moss-ink font-bold">
                  {data.summary.p50_latency_ms.toLocaleString()}
                </span>
                <span className="text-xs font-mono text-moss-soft">ms</span>
              </div>
              <span className="text-[10px] font-sans text-moss-soft mt-1 block">Median turnaround</span>
            </div>

            {/* p95 Latency */}
            <div className="p-4 sm:p-5 rounded-card bg-paper border border-line shadow-soft">
              <span className="text-[11px] font-mono uppercase text-moss-soft tracking-wider block">
                p95 Latency
              </span>
              <div className="mt-2 flex items-baseline gap-1">
                <span className="text-2xl sm:text-3xl font-serif text-moss-ink font-bold">
                  {data.summary.p95_latency_ms.toLocaleString()}
                </span>
                <span className="text-xs font-mono text-moss-soft">ms</span>
              </div>
              <span className="text-[10px] font-sans text-moss-soft mt-1 block">Tail latency cutoff</span>
            </div>

            {/* Tokens Used */}
            <div className="p-4 sm:p-5 rounded-card bg-paper border border-line shadow-soft">
              <span className="text-[11px] font-mono uppercase text-moss-soft tracking-wider block">
                Tokens Used
              </span>
              <span className="text-2xl sm:text-3xl font-serif text-moss-ink font-bold mt-2 block truncate">
                {data.summary.tokens_used.toLocaleString()}
              </span>
              <span className="text-[10px] font-sans text-moss-soft mt-1 block">Total tokens consumed</span>
            </div>

            {/* Estimated Cost */}
            <div className="p-4 sm:p-5 rounded-card bg-paper border border-line shadow-soft">
              <span className="text-[11px] font-mono uppercase text-moss-soft tracking-wider block">
                Estimated Cost
              </span>
              <div className="mt-2 flex items-baseline gap-1">
                <span className="text-2xl sm:text-3xl font-serif text-moss-ink font-bold">
                  ${data.summary.estimated_cost_usd.toFixed(4)}
                </span>
              </div>
              <span className="text-[10px] font-sans text-moss-soft mt-1 block">USD inference cost</span>
            </div>
          </section>

          {/* 3. Charts: Questions Per Day (Line), Latency by Route Type (Bar), Repairs Distribution (Bar) */}
          <section className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Chart 1: Questions per Day (Line) */}
            <div className="p-5 rounded-card bg-paper border border-line shadow-soft space-y-3">
              <div>
                <h3 className="font-heading text-base text-moss-ink">Questions Per Day</h3>
                <p className="text-[11px] font-sans text-moss-soft">Daily volume trend</p>
              </div>
              <div className="h-56 w-full pt-2">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.questions_per_day} margin={{ top: 10, right: 10, left: -25, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e4e2dd" />
                    <XAxis
                      dataKey="date"
                      tickLine={false}
                      axisLine={{ stroke: '#e4e2dd' }}
                      tick={{ fill: '#6c7766', fontSize: 10, fontFamily: 'DM Sans, sans-serif' }}
                    />
                    <YAxis
                      allowDecimals={false}
                      tickLine={false}
                      axisLine={{ stroke: '#e4e2dd' }}
                      tick={{ fill: '#6c7766', fontSize: 10, fontFamily: 'JetBrains Mono, monospace' }}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#fbfaf8',
                        borderColor: '#e4e2dd',
                        borderRadius: '10px',
                        fontSize: '11px',
                        fontFamily: 'DM Sans, sans-serif',
                      }}
                    />
                    <Line
                      type="monotone"
                      dataKey="questions_count"
                      name="Questions"
                      stroke="#2d7a5b"
                      strokeWidth={2}
                      dot={{ r: 3, fill: '#2d7a5b' }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Chart 2: Latency by Route Type (Bar) */}
            <div className="p-5 rounded-card bg-paper border border-line shadow-soft space-y-3">
              <div>
                <h3 className="font-heading text-base text-moss-ink">Latency by Route Type</h3>
                <p className="text-[11px] font-sans text-moss-soft">Average turnaround (ms)</p>
              </div>
              <div className="h-56 w-full pt-2">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.latency_by_route} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e4e2dd" />
                    <XAxis
                      dataKey="route_type"
                      tickLine={false}
                      axisLine={{ stroke: '#e4e2dd' }}
                      tick={{ fill: '#6c7766', fontSize: 10, fontFamily: 'DM Sans, sans-serif' }}
                    />
                    <YAxis
                      tickLine={false}
                      axisLine={{ stroke: '#e4e2dd' }}
                      tick={{ fill: '#6c7766', fontSize: 10, fontFamily: 'JetBrains Mono, monospace' }}
                      unit="ms"
                    />
                    <Tooltip
                      formatter={(val: number) => [`${val} ms`, 'Avg Latency']}
                      contentStyle={{
                        backgroundColor: '#fbfaf8',
                        borderColor: '#e4e2dd',
                        borderRadius: '10px',
                        fontSize: '11px',
                        fontFamily: 'DM Sans, sans-serif',
                      }}
                    />
                    <Bar dataKey="avg_latency_ms" radius={[6, 6, 0, 0]}>
                      {data.latency_by_route.map((entry) => (
                        <Cell key={entry.route_type} fill={ROUTE_COLORS[entry.route_type] || '#2d7a5b'} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Chart 3: Repairs Per Run Distribution (Bar) */}
            <div className="p-5 rounded-card bg-paper border border-line shadow-soft space-y-3">
              <div>
                <h3 className="font-heading text-base text-moss-ink">Repairs Distribution</h3>
                <p className="text-[11px] font-sans text-moss-soft">Self-correction retry attempts</p>
              </div>
              <div className="h-56 w-full pt-2">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.repairs_distribution} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e4e2dd" />
                    <XAxis
                      dataKey="repairs"
                      tickLine={false}
                      axisLine={{ stroke: '#e4e2dd' }}
                      tick={{ fill: '#6c7766', fontSize: 10, fontFamily: 'DM Sans, sans-serif' }}
                    />
                    <YAxis
                      allowDecimals={false}
                      tickLine={false}
                      axisLine={{ stroke: '#e4e2dd' }}
                      tick={{ fill: '#6c7766', fontSize: 10, fontFamily: 'JetBrains Mono, monospace' }}
                    />
                    <Tooltip
                      formatter={(val: number) => [`${val} runs`, 'Runs']}
                      contentStyle={{
                        backgroundColor: '#fbfaf8',
                        borderColor: '#e4e2dd',
                        borderRadius: '10px',
                        fontSize: '11px',
                        fontFamily: 'DM Sans, sans-serif',
                      }}
                    />
                    <Bar dataKey="count" fill="#8b6fb5" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </section>

          {/* 4. Tables: Slowest 10 Runs, Most Expensive 10 Runs, Common Error Codes */}
          <section className="space-y-6">
            {/* Table 1: Slowest 10 Runs */}
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="font-heading text-lg text-moss-ink">Slowest Execution Runs</h3>
                  <p className="text-xs font-sans text-moss-soft">
                    10 runs with the highest wall-clock turnaround times.
                  </p>
                </div>
              </div>
              <div className="w-full overflow-x-auto rounded-card border border-line bg-paper shadow-soft">
                <table className="w-full text-left text-xs font-sans border-collapse">
                  <thead className="bg-oat border-b border-line text-[11px] uppercase font-medium text-moss-soft">
                    <tr>
                      <th className="px-4 py-3 min-w-[240px]">Query / Question</th>
                      <th className="px-4 py-3">Route</th>
                      <th className="px-4 py-3 text-right">Latency</th>
                      <th className="px-4 py-3 text-right">Tokens</th>
                      <th className="px-4 py-3 text-center">Status</th>
                      <th className="px-4 py-3">Timestamp</th>
                      <th className="px-4 py-3 text-right">Langfuse Trace</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line">
                    {data.slowest_runs.map((r) => (
                      <tr key={r.id} className="hover:bg-oat/40 transition-colors">
                        <td className="px-4 py-3 text-moss-ink font-medium max-w-xs truncate">
                          {r.question}
                        </td>
                        <td className="px-4 py-3 font-mono text-[10px] text-moss-soft">
                          {r.route_type}
                        </td>
                        <td className="px-4 py-3 text-right font-mono font-bold text-danger">
                          {r.latency_ms.toLocaleString()} ms
                        </td>
                        <td className="px-4 py-3 text-right font-mono text-moss-soft">
                          {r.tokens.toLocaleString()}
                        </td>
                        <td className="px-4 py-3 text-center">
                          <Badge variant={r.status === 'DONE' ? 'success' : 'danger'}>
                            {r.status}
                          </Badge>
                        </td>
                        <td className="px-4 py-3 font-mono text-[10px] text-moss-soft">
                          {r.created_at}
                        </td>
                        <td className="px-4 py-3 text-right">
                          <a
                            href={r.trace_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-xs font-mono text-warning hover:underline inline-flex items-center gap-1 font-semibold"
                          >
                            <span>Trace</span>
                            <span>↗</span>
                          </a>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Table 2: Most Expensive 10 Runs */}
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="font-heading text-lg text-moss-ink">Most Expensive Execution Runs</h3>
                  <p className="text-xs font-sans text-moss-soft">
                    10 runs with the highest token ingestion and completion consumption.
                  </p>
                </div>
              </div>
              <div className="w-full overflow-x-auto rounded-card border border-line bg-paper shadow-soft">
                <table className="w-full text-left text-xs font-sans border-collapse">
                  <thead className="bg-oat border-b border-line text-[11px] uppercase font-medium text-moss-soft">
                    <tr>
                      <th className="px-4 py-3 min-w-[240px]">Query / Question</th>
                      <th className="px-4 py-3">Route</th>
                      <th className="px-4 py-3 text-right">Est. Cost</th>
                      <th className="px-4 py-3 text-right">Tokens</th>
                      <th className="px-4 py-3 text-right">Latency</th>
                      <th className="px-4 py-3 text-center">Status</th>
                      <th className="px-4 py-3">Timestamp</th>
                      <th className="px-4 py-3 text-right">Langfuse Trace</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line">
                    {data.most_expensive_runs.map((r) => (
                      <tr key={r.id} className="hover:bg-oat/40 transition-colors">
                        <td className="px-4 py-3 text-moss-ink font-medium max-w-xs truncate">
                          {r.question}
                        </td>
                        <td className="px-4 py-3 font-mono text-[10px] text-moss-soft">
                          {r.route_type}
                        </td>
                        <td className="px-4 py-3 text-right font-mono font-bold text-caramel">
                          ${r.cost_usd.toFixed(4)}
                        </td>
                        <td className="px-4 py-3 text-right font-mono text-moss-soft">
                          {r.tokens.toLocaleString()}
                        </td>
                        <td className="px-4 py-3 text-right font-mono text-moss-soft">
                          {r.latency_ms.toLocaleString()} ms
                        </td>
                        <td className="px-4 py-3 text-center">
                          <Badge variant={r.status === 'DONE' ? 'success' : 'danger'}>
                            {r.status}
                          </Badge>
                        </td>
                        <td className="px-4 py-3 font-mono text-[10px] text-moss-soft">
                          {r.created_at}
                        </td>
                        <td className="px-4 py-3 text-right">
                          <a
                            href={r.trace_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-xs font-mono text-warning hover:underline inline-flex items-center gap-1 font-semibold"
                          >
                            <span>Trace</span>
                            <span>↗</span>
                          </a>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Table 3: Most Common Error Codes */}
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="font-heading text-lg text-moss-ink">Failure Error Taxonomy</h3>
                  <p className="text-xs font-sans text-moss-soft">
                    Frequency breakdown of encountered execution and validation error codes.
                  </p>
                </div>
              </div>
              <div className="w-full overflow-x-auto rounded-card border border-line bg-paper shadow-soft">
                <table className="w-full text-left text-xs font-sans border-collapse">
                  <thead className="bg-oat border-b border-line text-[11px] uppercase font-medium text-moss-soft">
                    <tr>
                      <th className="px-4 py-3">Error Code</th>
                      <th className="px-4 py-3 min-w-[280px]">Description</th>
                      <th className="px-4 py-3 text-right">Occurrences</th>
                      <th className="px-4 py-3 text-right">% of Failures</th>
                      <th className="px-4 py-3 text-right">Sample Trace</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line">
                    {data.common_errors.length === 0 ? (
                      <tr>
                        <td colSpan={5} className="px-4 py-6 text-center text-moss-soft">
                          No errors recorded in the selected time window.
                        </td>
                      </tr>
                    ) : (
                      data.common_errors.map((e) => (
                        <tr key={e.error_code} className="hover:bg-oat/40 transition-colors">
                          <td className="px-4 py-3 font-mono font-bold text-danger text-[11px]">
                            {e.error_code}
                          </td>
                          <td className="px-4 py-3 text-moss-soft">{e.description}</td>
                          <td className="px-4 py-3 text-right font-mono font-semibold text-moss-ink">
                            {e.count}
                          </td>
                          <td className="px-4 py-3 text-right font-mono text-moss-soft">
                            {e.percentage}%
                          </td>
                          <td className="px-4 py-3 text-right">
                            <a
                              href={e.sample_trace_url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="text-xs font-mono text-warning hover:underline inline-flex items-center gap-1 font-semibold"
                            >
                              <span>View Sample</span>
                              <span>↗</span>
                            </a>
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </section>
        </>
      )}
    </div>
  );
};

export default Ops;
