import React from 'react';
import type { AgentStepTraceItem } from './types';

export interface StepsTraceProps {
  steps: AgentStepTraceItem[];
  className?: string;
}

/**
 * StepsTrace:
 * - Vertical timeline listing each agent step
 * - Displays duration for each step (e.g., 28ms, 140ms)
 * - Highlights repair notes with clear context and fixes
 */
export const StepsTrace: React.FC<StepsTraceProps> = ({
  steps,
  className = '',
}) => {
  if (!steps || steps.length === 0) {
    return (
      <div className={`p-8 text-center text-xs font-sans text-moss-soft ${className}`}>
        No agent execution steps recorded.
      </div>
    );
  }

  return (
    <div className={`w-full py-2 ${className}`}>
      <div className="relative border-l-2 border-line/70 ml-4 pl-6 space-y-6">
        {steps.map((st, idx) => {
          const isRepair =
            st.step.toUpperCase().includes('REPAIR') ||
            st.step.toUpperCase().includes('FIX') ||
            !!st.repairNote;

          const isFailed = st.status === 'failed';
          const isLast = idx === steps.length - 1;

          // Format duration badge
          const durationStr =
            st.durationFormatted ||
            (st.durationMs !== undefined ? `${st.durationMs}ms` : undefined);

          return (
            <div key={st.id || `trace-${idx}`} className="relative group">
              {/* Timeline Node Circle */}
              <span
                className={`absolute -left-[31px] top-1 w-3 h-3 rounded-full border-2 border-paper transition-all ${
                  isFailed
                    ? 'bg-danger ring-2 ring-danger/30'
                    : isRepair
                    ? 'bg-butter-dark ring-2 ring-butter-dark/30 animate-pulse'
                    : 'bg-mint-deep ring-2 ring-mint-deep/30'
                }`}
              />

              {/* Step Header: Name, Duration & Timestamp */}
              <div className="flex items-center justify-between text-xs mb-1.5">
                <div className="flex items-center gap-2">
                  <span className="font-mono font-semibold uppercase tracking-wider text-moss-ink text-xs">
                    {st.step}
                  </span>
                  {durationStr && (
                    <span className="px-2 py-0.5 rounded-full bg-oat text-[11px] font-mono text-moss-soft border border-line">
                      {durationStr}
                    </span>
                  )}
                </div>

                {st.timestamp && (
                  <span className="text-[11px] font-mono text-moss-soft">
                    {new Date(st.timestamp).toLocaleTimeString([], {
                      hour: '2-digit',
                      minute: '2-digit',
                      second: '2-digit',
                    })}
                  </span>
                )}
              </div>

              {/* Step Message */}
              <p className="text-xs sm:text-sm font-sans text-moss-ink leading-relaxed bg-paper p-3 rounded-xl border border-line/60 shadow-xs">
                {st.message}
              </p>

              {/* Repair Note Callout if applicable */}
              {st.repairNote && (
                <div className="mt-2.5 p-3 rounded-xl bg-butter/30 dark:bg-butter/15 border border-butter-dark/40 text-xs font-sans text-moss-ink space-y-1">
                  <div className="flex items-center gap-1.5 font-semibold text-butter-dark">
                    <span>⚡ Repair Note:</span>
                  </div>
                  <p className="leading-relaxed text-moss-ink">
                    {st.repairNote}
                  </p>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};

export default StepsTrace;
