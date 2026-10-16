import React from 'react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Cell,
} from 'recharts';
import type { FailureItem } from './types';

export interface FailureTypeChartProps {
  failures: FailureItem[];
  totalQuestions: number;
}

const FAILURE_COLORS: Record<string, string> = {
  'wrong table': '#d9534f',
  'wrong join': '#e07a5f',
  'wrong filter': '#e9a150',
  'bad aggregation': '#738290',
  'timeout': '#9b5de5',
  'refused': '#3d5a80',
};

/**
 * Failure-type chart and distribution breakdown covering:
 * - wrong table
 * - wrong join
 * - wrong filter
 * - bad aggregation
 * - timeout
 * - refused
 */
export function FailureTypeChart({ failures, totalQuestions }: FailureTypeChartProps): React.ReactElement {
  const totalFailures = failures.reduce((sum, f) => sum + f.count, 0);

  // Format data for chart
  const data = failures.map((f) => ({
    type: f.type,
    count: f.count,
    color: FAILURE_COLORS[f.type.toLowerCase()] || '#d9534f',
  }));

  return (
    <div className="p-6 rounded-card bg-paper border border-line shadow-soft space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <h3 className="font-heading text-lg text-moss-ink">Failure Categorization</h3>
          <p className="text-xs font-sans text-moss-soft">
            Granular taxonomy of failure modes across {totalQuestions} benchmark queries ({totalFailures} unpassed).
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs font-sans font-medium px-2.5 py-1 rounded-full bg-rose/40 text-danger border border-rose">
            Total Failures: <strong className="font-mono">{totalFailures}</strong>
          </span>
        </div>
      </div>

      {/* Failure Breakdown Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2 pt-2">
        {failures.map((f) => (
          <div
            key={f.type}
            className="p-3 rounded-card bg-oat/40 border border-line flex flex-col justify-between"
          >
            <span className="text-[10px] font-mono uppercase text-moss-soft leading-tight line-clamp-1">
              {f.type}
            </span>
            <div className="mt-2 flex items-baseline justify-between">
              <span className="text-xl font-serif text-moss-ink font-bold">
                {f.count}
              </span>
              <span className="text-[10px] font-mono text-moss-soft">
                {totalFailures > 0 ? `${((f.count / totalFailures) * 100).toFixed(0)}%` : '0%'}
              </span>
            </div>
            <div className="mt-2 h-1.5 w-full bg-oat rounded-full overflow-hidden">
              <div
                className="h-full rounded-full"
                style={{
                  width: totalFailures > 0 ? `${(f.count / totalFailures) * 100}%` : '0%',
                  backgroundColor: FAILURE_COLORS[f.type.toLowerCase()] || '#d9534f',
                }}
              />
            </div>
          </div>
        ))}
      </div>

      {/* Bar Chart Representation */}
      <div className="h-60 w-full pt-4">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 10, right: 10, left: -20, bottom: 20 }}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e4e2dd" />
            <XAxis
              dataKey="type"
              tickLine={false}
              axisLine={{ stroke: '#e4e2dd' }}
              tick={{ fill: '#6c7766', fontSize: 11, fontFamily: 'DM Sans, sans-serif' }}
            />
            <YAxis
              allowDecimals={false}
              tickLine={false}
              axisLine={{ stroke: '#e4e2dd' }}
              tick={{ fill: '#6c7766', fontSize: 11, fontFamily: 'JetBrains Mono, monospace' }}
            />
            <Tooltip
              formatter={(value: number) => [`${value} occurrences`, 'Count']}
              contentStyle={{
                backgroundColor: '#fbfaf8',
                borderColor: '#e4e2dd',
                borderRadius: '12px',
                fontSize: '12px',
                fontFamily: 'DM Sans, sans-serif',
              }}
            />
            <Bar dataKey="count" radius={[6, 6, 0, 0]}>
              {data.map((entry) => (
                <Cell key={entry.type} fill={entry.color} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

export default FailureTypeChart;
