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
import type { AblationData } from './types';

export interface AblationChartProps {
  ablation: AblationData;
}

interface ChartDatum {
  name: string;
  shortName: string;
  accuracy: number;
  color: string;
  description: string;
}

/** Custom tooltip rendering exact non-rounded accuracy percentage and description. */
function CustomTooltip({
  active,
  payload,
}: {
  active?: boolean;
  payload?: Array<{ payload: ChartDatum }>;
}): React.ReactElement | null {
  if (active && payload && payload.length > 0) {
    const data = payload[0].payload;
    return (
      <div className="bg-paper border border-line rounded-input p-3 shadow-warm text-xs font-sans">
        <p className="font-semibold text-moss-ink">{data.name}</p>
        <p className="font-mono text-sm font-bold mt-1" style={{ color: data.color }}>
          {data.accuracy}% Accuracy
        </p>
        <p className="text-[11px] text-moss-soft mt-1 max-w-[200px] leading-tight">
          {data.description}
        </p>
      </div>
    );
  }
  return null;
}

/**
 * Bar chart comparing execution accuracy across ablation conditions:
 * - Baseline (zero-shot direct prompt)
 * - Agent without retrieval (lacks schema & glossary context)
 * - Agent without retries (no AST correction loop)
 * - Full QueryMind agent
 */
export function AblationChart({ ablation }: AblationChartProps): React.ReactElement {
  const chartData: ChartDatum[] = [
    {
      name: 'Plain-Prompt Baseline',
      shortName: 'Baseline',
      accuracy: ablation.baseline,
      color: '#c4823f', // Caramel
      description: 'Zero-shot prompt without schema indexing, few-shot examples, or validation loops.',
    },
    {
      name: 'Agent (No Retrieval)',
      shortName: 'No Retrieval',
      accuracy: ablation.agent_no_retrieval,
      color: '#7b8f9e', // Steel / Slate
      description: 'Generates SQL without semantic schema ranking or few-shot demonstration retrieval.',
    },
    {
      name: 'Agent (No Retries)',
      shortName: 'No Retries',
      accuracy: ablation.agent_no_retries,
      color: '#8b6fb5', // Lilac deep
      description: 'Single-turn generation without feedback from AST parsing or PostgreSQL dry-runs.',
    },
    {
      name: 'Full Multi-Turn Agent',
      shortName: 'Full Agent',
      accuracy: ablation.agent_full,
      color: '#2d7a5b', // Mint deep
      description: 'Production agent featuring FAISS few-shot retrieval, schema indexing, and auto-retry.',
    },
  ];

  return (
    <div className="p-6 rounded-card bg-paper border border-line shadow-soft space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <h3 className="font-heading text-lg text-moss-ink">Ablation Study Comparison</h3>
          <p className="text-xs font-sans text-moss-soft">
            Execution accuracy across architectural configurations and ablation stages.
          </p>
        </div>
        <div className="flex items-center gap-3 text-xs font-sans">
          <span className="flex items-center gap-1.5">
            <span className="w-3 h-3 rounded bg-[#c4823f]" /> Baseline
          </span>
          <span className="flex items-center gap-1.5">
            <span className="w-3 h-3 rounded bg-[#2d7a5b]" /> Full Agent
          </span>
        </div>
      </div>

      <div className="h-72 w-full pt-4">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={chartData} margin={{ top: 10, right: 10, left: -20, bottom: 20 }}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e4e2dd" />
            <XAxis
              dataKey="shortName"
              tickLine={false}
              axisLine={{ stroke: '#e4e2dd' }}
              tick={{ fill: '#6c7766', fontSize: 12, fontFamily: 'DM Sans, sans-serif' }}
            />
            <YAxis
              domain={[0, 100]}
              tickLine={false}
              axisLine={{ stroke: '#e4e2dd' }}
              tick={{ fill: '#6c7766', fontSize: 11, fontFamily: 'JetBrains Mono, monospace' }}
              unit="%"
            />
            <Tooltip content={<CustomTooltip />} />
            <Bar dataKey="accuracy" radius={[8, 8, 0, 0]}>
              {chartData.map((entry) => (
                <Cell key={entry.name} fill={entry.color} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

export default AblationChart;
