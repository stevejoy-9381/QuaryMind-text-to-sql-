import React, { useState } from 'react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  LineChart,
  Line,
  PieChart,
  Pie,
  Cell,
  ScatterChart,
  Scatter,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from 'recharts';
import type { ChartSpec } from './types';
import { ResultTable } from './ResultTable';

export interface ResultChartProps {
  spec: ChartSpec;
  data: Record<string, unknown>[];
  columns?: string[];
  totalRowCount?: number;
  isTruncated?: boolean;
  className?: string;
}

/**
 * Series palette colors taken in exact specification order:
 * 1. lilac-deep (#6C4FD1)
 * 2. mint-deep (#2E7D57)
 * 3. flare (#FF5A36)
 * 4. butter-dark (#C28B1E)
 * 5. rose-dark (#C94A6E)
 */
export const SERIES_COLORS = [
  '#6C4FD1', // lilac-deep
  '#2E7D57', // mint-deep
  '#FF5A36', // flare
  '#C28B1E', // butter-dark
  '#C94A6E', // rose-dark
];

/** Custom Paper Tooltip */
const PaperTooltip: React.FC<any> = ({ active, payload, label }) => {
  if (active && payload && payload.length) {
    return (
      <div className="bg-paper border border-line rounded-xl p-3 shadow-soft text-moss-ink text-xs font-sans">
        {label !== undefined && (
          <p className="font-semibold text-moss-ink mb-1.5 border-b border-line/60 pb-1">
            {label}
          </p>
        )}
        <div className="space-y-1">
          {payload.map((entry: any, index: number) => {
            const val = entry.value;
            const formattedVal =
              typeof val === 'number'
                ? new Intl.NumberFormat('en-IN').format(val)
                : String(val);

            return (
              <div key={`tooltip-${index}`} className="flex items-center gap-2">
                <span
                  className="w-2.5 h-2.5 rounded-full"
                  style={{ backgroundColor: entry.color || entry.fill }}
                />
                <span className="text-moss-soft">{entry.name || 'Value'}:</span>
                <span className="font-mono font-medium text-moss-ink">
                  {formattedVal}
                </span>
              </div>
            );
          })}
        </div>
      </div>
    );
  }
  return null;
};

/**
 * ResultChart:
 * - Line, Bar, Pie, Scatter chosen from ChartSpec
 * - Series colors in order from lilac-deep, mint-deep, flare, butter-dark, rose-dark
 * - Labelled axes
 * - Tooltip in paper card
 * - Toggle to switch between visual chart and structured table
 */
export const ResultChart: React.FC<ResultChartProps> = ({
  spec,
  data,
  columns,
  totalRowCount,
  isTruncated,
  className = '',
}) => {
  const [viewMode, setViewMode] = useState<'chart' | 'table'>('chart');

  // Derive series keys
  const yKeys = Array.isArray(spec.y) ? spec.y : [spec.y];
  const xKey = spec.x;
  const inferredColumns = columns || (data.length > 0 ? Object.keys(data[0]) : []);

  // Format tick labels
  const formatTick = (val: any) => {
    if (typeof val === 'number') {
      if (val >= 10000000) return `${(val / 10000000).toFixed(1)} Cr`;
      if (val >= 100000) return `${(val / 100000).toFixed(1)} L`;
      if (val >= 1000) return `${(val / 1000).toFixed(0)}k`;
      return String(val);
    }
    return String(val);
  };

  return (
    <div className={`w-full flex flex-col gap-3 ${className}`}>
      {/* Header Bar with Chart Title and View Toggle */}
      <div className="flex items-center justify-between pb-1">
        <div>
          {spec.title && (
            <h4 className="font-heading text-lg font-normal text-moss-ink">
              {spec.title}
            </h4>
          )}
          <span className="text-xs font-sans text-moss-soft">
            Plotted by <span className="font-medium text-moss-ink">{xKey}</span> vs{' '}
            <span className="font-medium text-moss-ink">{yKeys.join(', ')}</span>
          </span>
        </div>

        {/* Chart / Table View Toggle */}
        <div className="inline-flex p-0.5 rounded-full border border-line bg-oat/50 text-xs font-sans">
          <button
            type="button"
            onClick={() => setViewMode('chart')}
            className={`px-3 py-1 rounded-full transition-colors cursor-pointer ${
              viewMode === 'chart'
                ? 'bg-paper text-moss-ink font-medium shadow-xs'
                : 'text-moss-soft hover:text-moss-ink'
            }`}
          >
            Chart
          </button>
          <button
            type="button"
            onClick={() => setViewMode('table')}
            className={`px-3 py-1 rounded-full transition-colors cursor-pointer ${
              viewMode === 'table'
                ? 'bg-paper text-moss-ink font-medium shadow-xs'
                : 'text-moss-soft hover:text-moss-ink'
            }`}
          >
            Table
          </button>
        </div>
      </div>

      {/* Render Table when toggled */}
      {viewMode === 'table' ? (
        <ResultTable
          columns={inferredColumns}
          rows={data}
          totalRowCount={totalRowCount}
          isTruncated={isTruncated}
        />
      ) : (
        /* Render Recharts Visualizations */
        <div className="w-full h-72 sm:h-80 bg-paper rounded-2xl border border-line p-4 shadow-soft">
          <ResponsiveContainer width="100%" height="100%">
            {spec.kind === 'line' ? (
              <LineChart data={data} margin={{ top: 10, right: 20, left: 10, bottom: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2d9c6" opacity={0.6} />
                <XAxis
                  dataKey={xKey}
                  tick={{ fontSize: 11, fill: '#5b6b61' }}
                  label={
                    spec.xLabel
                      ? { value: spec.xLabel, position: 'insideBottom', offset: -10, fill: '#5b6b61', fontSize: 11 }
                      : undefined
                  }
                />
                <YAxis
                  tick={{ fontSize: 11, fill: '#5b6b61' }}
                  tickFormatter={formatTick}
                  label={
                    spec.yLabel
                      ? { value: spec.yLabel, angle: -90, position: 'insideLeft', fill: '#5b6b61', fontSize: 11 }
                      : undefined
                  }
                />
                <Tooltip content={<PaperTooltip />} />
                {yKeys.length > 1 && <Legend wrapperStyle={{ fontSize: 12, paddingTop: 10 }} />}
                {yKeys.map((key, idx) => (
                  <Line
                    key={key}
                    type="monotone"
                    dataKey={key}
                    stroke={SERIES_COLORS[idx % SERIES_COLORS.length]}
                    strokeWidth={2.5}
                    dot={{ r: 3.5, fill: SERIES_COLORS[idx % SERIES_COLORS.length] }}
                    activeDot={{ r: 5 }}
                  />
                ))}
              </LineChart>
            ) : spec.kind === 'pie' ? (
              <PieChart margin={{ top: 10, right: 10, left: 10, bottom: 10 }}>
                <Tooltip content={<PaperTooltip />} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Pie
                  data={data}
                  dataKey={yKeys[0]}
                  nameKey={xKey}
                  cx="50%"
                  cy="50%"
                  outerRadius={85}
                  innerRadius={45}
                  paddingAngle={3}
                >
                  {data.map((_, index) => (
                    <Cell
                      key={`cell-${index}`}
                      fill={SERIES_COLORS[index % SERIES_COLORS.length]}
                    />
                  ))}
                </Pie>
              </PieChart>
            ) : spec.kind === 'scatter' ? (
              <ScatterChart margin={{ top: 10, right: 20, left: 10, bottom: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2d9c6" opacity={0.6} />
                <XAxis
                  dataKey={xKey}
                  type="number"
                  name={spec.xLabel || xKey}
                  tick={{ fontSize: 11, fill: '#5b6b61' }}
                  tickFormatter={formatTick}
                />
                <YAxis
                  dataKey={yKeys[0]}
                  type="number"
                  name={spec.yLabel || yKeys[0]}
                  tick={{ fontSize: 11, fill: '#5b6b61' }}
                  tickFormatter={formatTick}
                />
                <Tooltip content={<PaperTooltip />} />
                <Scatter
                  name={spec.title || 'Data distribution'}
                  data={data}
                  fill={SERIES_COLORS[0]}
                />
              </ScatterChart>
            ) : (
              /* Default: Bar Chart */
              <BarChart data={data} margin={{ top: 10, right: 20, left: 10, bottom: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2d9c6" opacity={0.6} />
                <XAxis
                  dataKey={xKey}
                  tick={{ fontSize: 11, fill: '#5b6b61' }}
                  label={
                    spec.xLabel
                      ? { value: spec.xLabel, position: 'insideBottom', offset: -10, fill: '#5b6b61', fontSize: 11 }
                      : undefined
                  }
                />
                <YAxis
                  tick={{ fontSize: 11, fill: '#5b6b61' }}
                  tickFormatter={formatTick}
                  label={
                    spec.yLabel
                      ? { value: spec.yLabel, angle: -90, position: 'insideLeft', fill: '#5b6b61', fontSize: 11 }
                      : undefined
                  }
                />
                <Tooltip content={<PaperTooltip />} />
                {yKeys.length > 1 && <Legend wrapperStyle={{ fontSize: 12, paddingTop: 10 }} />}
                {yKeys.map((key, idx) => (
                  <Bar
                    key={key}
                    dataKey={key}
                    fill={SERIES_COLORS[idx % SERIES_COLORS.length]}
                    radius={[4, 4, 0, 0]}
                  />
                ))}
              </BarChart>
            )}
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
};

export default ResultChart;
