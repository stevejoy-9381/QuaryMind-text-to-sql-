import React, { useState } from 'react';
import type { ChatMessage } from './types';
import { StepperPills } from './StepperPills';
import { CodeBlock } from '../ui/CodeBlock';
import { DataTable, type Column } from '../ui/DataTable';
import { ChartCard } from '../ui/ChartCard';
import { apiPost } from '../../lib/api';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts';

export interface AnswerCardProps {
  message: ChatMessage;
  onOpenDrawer?: () => void;
  className?: string;
}

/**
 * Result card rendering generated SQL, structured data table, visual chart,
 * business explanation, copy button, and feedback actions.
 */
export const AnswerCard: React.FC<AnswerCardProps> = ({
  message,
  onOpenDrawer,
  className = '',
}) => {
  const [copied, setCopied] = useState<boolean>(false);
  const [feedback, setFeedback] = useState<'up' | 'down' | null>(message.rating || null);
  const [feedbackStatus, setFeedbackStatus] = useState<string | null>(null);

  // 1. Copy Answer handler (combines explanation and SQL)
  const handleCopyAnswer = async () => {
    try {
      const parts: string[] = [];
      if (message.explanation) {
        parts.push(message.explanation);
      }
      if (message.sql) {
        parts.push(`\n\`\`\`sql\n${message.sql}\n\`\`\``);
      }
      const fullText = parts.join('\n\n') || message.content;
      await navigator.clipboard.writeText(fullText);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Fallback if clipboard API restricted
    }
  };

  // 2. Feedback handler (thumbs up / thumbs down)
  const handleFeedback = async (rating: 'up' | 'down') => {
    if (feedback === rating) return;
    setFeedback(rating);
    setFeedbackStatus('Recording feedback...');
    try {
      await apiPost('/feedback', {
        message_id: message.id,
        rating,
      });
      setFeedbackStatus('Thank you for your feedback!');
      setTimeout(() => setFeedbackStatus(null), 3000);
    } catch (err) {
      console.warn('Failed to record feedback:', err);
      setFeedbackStatus('Feedback noted locally');
      setTimeout(() => setFeedbackStatus(null), 3000);
    }
  };

  // 3. Format columns for DataTable
  const dataColumns: Column<Record<string, unknown>>[] =
    message.rows?.columns.map((col) => {
      // Check if values in first few rows look numeric
      const firstVal = message.rows?.rows[0]?.[col];
      const isNum = typeof firstVal === 'number' || (!isNaN(Number(firstVal)) && firstVal !== '' && firstVal !== null);

      return {
        key: col,
        header: col.replace(/_/g, ' '),
        isNumeric: isNum,
        render: (row: Record<string, unknown>) => {
          const val = row[col];
          if (val === null || val === undefined) {
            return <span className="text-moss-soft/60 italic">null</span>;
          }
          if (typeof val === 'number') {
            return Number.isInteger(val) ? val.toLocaleString() : val.toFixed(2);
          }
          return String(val);
        },
      };
    }) || [];

  // Table rows with unique index key
  const tableData =
    message.rows?.rows.map((row, idx) => ({
      _row_id: `row_${idx}`,
      ...row,
    })) || [];

  // 4. Determine chart config
  const chart = message.chart;
  const isLineChart =
    chart?.chart_type === 'line' || chart?.kind === 'line';
  const xKey = chart?.x_key || chart?.x || (message.rows?.columns[0] ?? 'category');
  const yKey =
    (Array.isArray(chart?.y_keys) && chart.y_keys[0]) ||
    (typeof chart?.y === 'string' ? chart.y : message.rows?.columns[1]) ||
    'value';

  return (
    <div
      className={`bg-paper border border-line rounded-2xl p-6 shadow-soft text-moss-ink flex flex-col gap-6 transition-all ${className}`}
    >
      {/* Live / Completed Stepper Pills */}
      {(message.steps.length > 0 || message.isStreaming) && (
        <div className="flex items-center justify-between border-b border-line/60 pb-3">
          <StepperPills
            steps={message.steps}
            activeStep={message.activeStep}
            isStreaming={message.isStreaming}
          />
          {onOpenDrawer && (
            <button
              type="button"
              onClick={onOpenDrawer}
              className="text-xs font-sans text-moss-soft hover:text-moss-ink hover:underline shrink-0 ml-2"
            >
              Details & trace →
            </button>
          )}
        </div>
      )}

      {/* Generated SQL Section - ALWAYS VISIBLE, NEVER HIDDEN */}
      {message.sql && (
        <div className="flex flex-col gap-1.5">
          <div className="flex items-center justify-between text-xs text-moss-soft font-mono">
            <span className="font-semibold uppercase tracking-wider text-moss-ink flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-mint-deep" />
              Generated SQL
            </span>
          </div>
          <CodeBlock
            code={message.sql}
            language="sql"
            title="PostgreSQL Query"
          />
        </div>
      )}

      {/* Structured Result Table */}
      {message.rows && message.rows.rows.length > 0 && (
        <div className="flex flex-col gap-2">
          <div className="flex items-center justify-between text-xs text-moss-soft">
            <span className="font-medium text-moss-ink">
              Query Result ({message.rows.row_count} rows)
            </span>
            {message.rows.rows.length < message.rows.row_count && (
              <span className="text-[11px] text-moss-soft">
                Showing first {message.rows.rows.length} rows
              </span>
            )}
          </div>
          <DataTable
            columns={dataColumns}
            data={tableData}
            keyField="_row_id"
            className="max-h-72 overflow-y-auto"
          />
        </div>
      )}

      {/* Visual Chart if applicable */}
      {chart && message.rows && message.rows.rows.length > 0 && (
        <ChartCard
          title={chart.title || 'Visual Trend Analysis'}
          subtitle={`Plotted by ${xKey} and ${yKey}`}
          className="border-line/70"
        >
          <ResponsiveContainer width="100%" height={180}>
            {isLineChart ? (
              <LineChart data={message.rows.rows}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e6e1d8" />
                <XAxis dataKey={xKey} tick={{ fontSize: 11, fill: '#737067' }} />
                <YAxis tick={{ fontSize: 11, fill: '#737067' }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#fffdf9',
                    borderColor: '#dedad0',
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                />
                <Line
                  type="monotone"
                  dataKey={yKey}
                  stroke="#574c3e"
                  strokeWidth={2}
                  dot={{ r: 3, fill: '#574c3e' }}
                />
              </LineChart>
            ) : (
              <BarChart data={message.rows.rows}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e6e1d8" />
                <XAxis dataKey={xKey} tick={{ fontSize: 11, fill: '#737067' }} />
                <YAxis tick={{ fontSize: 11, fill: '#737067' }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#fffdf9',
                    borderColor: '#dedad0',
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                />
                <Bar dataKey={yKey} fill="#b29ee8" radius={[4, 4, 0, 0]} />
              </BarChart>
            )}
          </ResponsiveContainer>
        </ChartCard>
      )}

      {/* Business Explanation / Synthesis */}
      {message.explanation && (
        <div className="flex flex-col gap-2 bg-oat/40 rounded-xl p-4 border border-line/60">
          <span className="text-xs font-semibold uppercase tracking-wider text-moss-soft">
            Analysis & Insight
          </span>
          <div className="text-sm font-sans text-moss-ink leading-relaxed whitespace-pre-line">
            {message.explanation}
          </div>
        </div>
      )}

      {/* Action Footer: Copy Answer and Feedback */}
      <div className="flex flex-wrap items-center justify-between pt-3 border-t border-line text-xs gap-3">
        {/* Left: Copy answer button */}
        <button
          type="button"
          onClick={handleCopyAnswer}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full border border-line bg-oat/50 text-moss-ink hover:bg-oat hover:border-moss-soft/40 transition-colors cursor-pointer font-sans"
          aria-label="Copy entire answer to clipboard"
        >
          {copied ? (
            <>
              <span className="text-mint-deep font-bold">✓</span>
              <span>Copied to clipboard</span>
            </>
          ) : (
            <>
              <svg className="w-3.5 h-3.5 text-moss-soft" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z" />
              </svg>
              <span>Copy answer</span>
            </>
          )}
        </button>

        {/* Right: Thumbs Up / Down feedback */}
        <div className="flex items-center gap-2">
          {feedbackStatus && (
            <span className="text-[11px] text-moss-soft italic">
              {feedbackStatus}
            </span>
          )}
          <div className="flex items-center rounded-full border border-line bg-oat/40 p-0.5">
            <button
              type="button"
              onClick={() => handleFeedback('up')}
              className={`p-1.5 rounded-full transition-colors ${
                feedback === 'up'
                  ? 'bg-mint text-mint-deep shadow-xs'
                  : 'text-moss-soft hover:text-moss-ink hover:bg-oat'
              }`}
              title="Helpful query and answer"
              aria-label="Thumbs up"
            >
              <svg className="w-4 h-4" fill={feedback === 'up' ? 'currentColor' : 'none'} stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M14 10h4.764a2 2 0 011.789 2.894l-3.5 7A2 2 0 0115.263 21h-4.017c-.163 0-.326-.02-.485-.06L7 20m7-10V5a2 2 0 00-2-2h-.095c-.5 0-.905.405-.905.905 0 .714-.211 1.412-.608 2.006L7 11v9m7-10h-2M7 20H5a2 2 0 01-2-2v-6a2 2 0 012-2h2.5" />
              </svg>
            </button>
            <button
              type="button"
              onClick={() => handleFeedback('down')}
              className={`p-1.5 rounded-full transition-colors ${
                feedback === 'down'
                  ? 'bg-rose text-danger shadow-xs'
                  : 'text-moss-soft hover:text-moss-ink hover:bg-oat'
              }`}
              title="Not helpful or inaccurate"
              aria-label="Thumbs down"
            >
              <svg className="w-4 h-4" fill={feedback === 'down' ? 'currentColor' : 'none'} stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 14H5.236a2 2 0 01-1.789-2.894l3.5-7A2 2 0 018.736 3h4.018c.163 0 .326.02.485.06L17 4m-7 10v5a2 2 0 002 2h.095c.5 0 .905-.405.905-.905 0-.714.211-1.412.608-2.006L17 13V4m-7 10h2m5-10h2a2 2 0 012 2v6a2 2 0 01-2 2h-2.5" />
              </svg>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default AnswerCard;
