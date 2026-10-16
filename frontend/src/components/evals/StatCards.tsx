import React from 'react';
import type { RunSummary } from './types';

export interface StatCardsProps {
  summary: RunSummary;
}

/** Render formatted difference pill with directional indicator. */
function renderDiff(diff: number, unit: string, invertColor = false): React.ReactElement {
  const isZero = Math.abs(diff) < 0.0001;
  const isPositive = diff > 0;

  // For latency and cost, a negative difference (decrease) is positive/good
  const isGood = invertColor ? !isPositive : isPositive;

  const sign = isPositive ? '+' : '';
  const formattedVal = Number.isInteger(diff)
    ? diff
    : unit === '$'
    ? diff.toFixed(4)
    : diff.toFixed(1);

  return (
    <span
      className={`inline-flex items-center gap-0.5 text-xs font-mono font-medium px-2 py-0.5 rounded-full ${
        isZero
          ? 'bg-oat text-moss-soft'
          : isGood
          ? 'bg-mint/40 text-mint-deep'
          : 'bg-rose/40 text-danger'
      }`}
    >
      {isZero ? (
        '0.0 vs prior'
      ) : (
        <>
          <span>{isPositive ? '▲' : '▼'}</span>
          <span>
            {unit === '$' ? `${sign}$${Math.abs(diff).toFixed(4)}` : `${sign}${formattedVal}${unit}`}
          </span>
          <span className="text-[10px] text-moss-soft ml-0.5 font-sans">vs prior</span>
        </>
      )}
    </span>
  );
}

/**
 * Top row of 4 benchmark stat cards:
 * 1. Execution accuracy
 * 2. Baseline accuracy
 * 3. Average latency
 * 4. Average cost per question
 * Each displaying exact stored run numbers and differences against previous run.
 */
export function StatCards({ summary }: StatCardsProps): React.ReactElement {
  const prev = summary.previous_run;

  const execDiff = prev ? summary.execution_accuracy - prev.execution_accuracy : 0;
  const baseDiff = prev ? summary.baseline_accuracy - prev.baseline_accuracy : 0;
  const latDiff = prev ? summary.avg_latency_ms - prev.avg_latency_ms : 0;
  const costDiff = prev ? summary.avg_cost_usd - prev.avg_cost_usd : 0;

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      {/* 1. Execution Accuracy */}
      <div className="p-5 rounded-card bg-paper border border-line shadow-soft flex flex-col justify-between">
        <div>
          <span className="text-xs font-mono uppercase text-moss-soft tracking-wider">
            Execution Accuracy
          </span>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-3xl sm:text-4xl font-serif text-moss-ink font-bold">
              {summary.execution_accuracy}%
            </span>
          </div>
        </div>
        <div className="mt-3 pt-3 border-t border-line flex items-center justify-between">
          <span className="text-xs font-sans text-moss-soft">Full Multi-Turn Agent</span>
          {prev && renderDiff(execDiff, '%')}
        </div>
      </div>

      {/* 2. Baseline Accuracy */}
      <div className="p-5 rounded-card bg-paper border border-line shadow-soft flex flex-col justify-between">
        <div>
          <span className="text-xs font-mono uppercase text-moss-soft tracking-wider">
            Baseline Accuracy
          </span>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-3xl sm:text-4xl font-serif text-moss-ink font-bold">
              {summary.baseline_accuracy}%
            </span>
          </div>
        </div>
        <div className="mt-3 pt-3 border-t border-line flex items-center justify-between">
          <span className="text-xs font-sans text-moss-soft">Zero-Shot Direct Prompt</span>
          {prev && renderDiff(baseDiff, '%')}
        </div>
      </div>

      {/* 3. Average Latency */}
      <div className="p-5 rounded-card bg-paper border border-line shadow-soft flex flex-col justify-between">
        <div>
          <span className="text-xs font-mono uppercase text-moss-soft tracking-wider">
            Average Latency
          </span>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-3xl sm:text-4xl font-serif text-moss-ink font-bold">
              {summary.avg_latency_ms.toLocaleString()}
            </span>
            <span className="text-sm font-mono text-moss-soft">ms</span>
          </div>
        </div>
        <div className="mt-3 pt-3 border-t border-line flex items-center justify-between">
          <span className="text-xs font-sans text-moss-soft">End-to-End Turn</span>
          {prev && renderDiff(latDiff, 'ms', true)}
        </div>
      </div>

      {/* 4. Average Cost Per Question */}
      <div className="p-5 rounded-card bg-paper border border-line shadow-soft flex flex-col justify-between">
        <div>
          <span className="text-xs font-mono uppercase text-moss-soft tracking-wider">
            Average Cost / Question
          </span>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-3xl sm:text-4xl font-serif text-moss-ink font-bold">
              ${summary.avg_cost_usd.toFixed(4)}
            </span>
            <span className="text-sm font-mono text-moss-soft">USD</span>
          </div>
        </div>
        <div className="mt-3 pt-3 border-t border-line flex items-center justify-between">
          <span className="text-xs font-sans text-moss-soft">Token Ingestion & Gen</span>
          {prev && renderDiff(costDiff, '$', true)}
        </div>
      </div>
    </div>
  );
}

export default StatCards;
