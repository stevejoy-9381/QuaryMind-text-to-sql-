import React, { useState } from 'react';
import type { ChatStep } from './types';
import { CodeBlock } from '../ui/CodeBlock';

export interface StepsDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  steps: ChatStep[];
  activeStep?: string;
  sql?: string;
  explanation?: string;
  isStreaming?: boolean;
}

/**
 * 360px closable right drawer showing real-time Agent steps execution trace and generated SQL.
 */
export const StepsDrawer: React.FC<StepsDrawerProps> = ({
  isOpen,
  onClose,
  steps,
  activeStep,
  sql,
  explanation,
  isStreaming = false,
}) => {
  const [activeTab, setActiveTab] = useState<'steps' | 'sql'>('steps');

  if (!isOpen) return null;

  return (
    <aside
      className="fixed inset-y-0 right-0 w-[360px] bg-paper/95 backdrop-blur-md border-l border-line shadow-card z-30 flex flex-col transition-all duration-normal"
      aria-label="Agent execution trace and SQL drawer"
    >
      {/* Drawer Header */}
      <div className="h-16 px-5 border-b border-line flex items-center justify-between shrink-0">
        <div className="flex items-center gap-2">
          <span className="w-2.5 h-2.5 rounded-full bg-lilac-deep" />
          <h2 className="font-heading text-lg font-normal text-moss-ink">
            Trace & Inspection
          </h2>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="p-1.5 rounded-lg text-moss-soft hover:text-moss-ink hover:bg-oat transition-colors cursor-pointer"
          aria-label="Close drawer"
        >
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
          </svg>
        </button>
      </div>

      {/* Tabs */}
      <div className="flex border-b border-line bg-oat/40 px-5 pt-2 gap-4 shrink-0 text-xs font-sans font-medium">
        <button
          type="button"
          onClick={() => setActiveTab('steps')}
          className={`pb-2 border-b-2 transition-colors cursor-pointer ${
            activeTab === 'steps'
              ? 'border-moss-ink text-moss-ink font-semibold'
              : 'border-transparent text-moss-soft hover:text-moss-ink'
          }`}
        >
          Agent Steps ({steps.length})
        </button>
        <button
          type="button"
          onClick={() => setActiveTab('sql')}
          className={`pb-2 border-b-2 transition-colors cursor-pointer ${
            activeTab === 'sql'
              ? 'border-moss-ink text-moss-ink font-semibold'
              : 'border-transparent text-moss-soft hover:text-moss-ink'
          }`}
        >
          SQL Query {sql ? '✓' : ''}
        </button>
      </div>

      {/* Drawer Content */}
      <div
        className="flex-1 overflow-y-auto p-5 text-sm font-sans space-y-4"
        aria-live="polite"
      >
        {activeTab === 'steps' ? (
          <div className="space-y-3">
            {steps.length === 0 ? (
              <div className="text-center py-12 text-moss-soft text-xs">
                {isStreaming
                  ? 'Connecting to execution engine...'
                  : 'No execution steps recorded yet.'}
              </div>
            ) : (
              <div className="relative border-l border-line/80 ml-3 pl-4 space-y-4">
                {steps.map((st, idx) => {
                  const isCurrent = isStreaming && activeStep === st.step;
                  return (
                    <div key={`${st.id}-${idx}`} className="relative group">
                      {/* Node circle */}
                      <span
                        className={`absolute -left-[21px] top-1 w-2.5 h-2.5 rounded-full border ${
                          isCurrent
                            ? 'bg-lilac ring-2 ring-lilac-deep border-lilac-deep animate-pulse'
                            : 'bg-mint-deep border-paper'
                        }`}
                      />
                      <div className="flex items-center justify-between text-xs text-moss-soft mb-0.5">
                        <span className="font-mono font-medium text-moss-ink uppercase tracking-wider text-[11px]">
                          {st.step}
                        </span>
                        {st.timestamp && (
                          <span className="text-[10px] text-moss-soft font-mono">
                            {new Date(st.timestamp).toLocaleTimeString([], {
                              hour: '2-digit',
                              minute: '2-digit',
                              second: '2-digit',
                            })}
                          </span>
                        )}
                      </div>
                      <p className="text-xs text-moss-ink leading-relaxed bg-oat/50 p-2.5 rounded-xl border border-line/50">
                        {st.message}
                      </p>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        ) : (
          <div className="space-y-4">
            {sql ? (
              <>
                <div className="flex items-center justify-between">
                  <span className="text-xs font-mono uppercase text-moss-soft tracking-wider">
                    PostgreSQL Executed Query
                  </span>
                </div>
                <CodeBlock code={sql} language="sql" title="Target SQL" />
                {explanation && (
                  <div className="p-3 bg-oat/60 rounded-xl border border-line text-xs leading-relaxed text-moss-ink">
                    <span className="font-semibold block mb-1">SQL Rationale:</span>
                    {explanation}
                  </div>
                )}
              </>
            ) : (
              <div className="text-center py-12 text-moss-soft text-xs">
                SQL has not been generated for this query yet.
              </div>
            )}
          </div>
        )}
      </div>
    </aside>
  );
};

export default StepsDrawer;
