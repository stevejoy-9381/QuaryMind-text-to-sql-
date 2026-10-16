import React from 'react';
import type { ChatErrorPayload } from './types';

export interface ErrorCardProps {
  error: ChatErrorPayload;
  onTryRephrase?: () => void;
  className?: string;
}

/**
 * Rose card rendering structured errors with actionable hints and a 'Try rephrasing' button
 * to refocus the composer.
 */
export const ErrorCard: React.FC<ErrorCardProps> = ({
  error,
  onTryRephrase,
  className = '',
}) => {
  return (
    <div
      className={`rounded-2xl border border-danger/30 bg-rose/25 p-5 shadow-soft text-moss-ink transition-all ${className}`}
      role="alert"
    >
      <div className="flex items-center gap-2 mb-2">
        <span className="w-2.5 h-2.5 rounded-full bg-danger" />
        <span className="text-xs font-semibold uppercase tracking-wider text-danger font-mono">
          {error.code || 'AGENT_ERROR'}
        </span>
      </div>

      <p className="text-sm font-sans font-medium text-moss-ink mb-1.5">
        {error.message || 'The agent was unable to complete this query.'}
      </p>

      {error.hint && (
        <p className="text-xs font-sans text-moss-soft/90 mb-4 bg-paper/60 p-2.5 rounded-xl border border-danger/15">
          <span className="font-semibold text-moss-ink">Hint: </span>
          {error.hint}
        </p>
      )}

      {onTryRephrase && (
        <div className="flex justify-end">
          <button
            type="button"
            onClick={onTryRephrase}
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-sans font-medium rounded-full bg-paper text-danger border border-danger/30 hover:bg-danger hover:text-white transition-all shadow-xs"
          >
            <svg
              className="w-3.5 h-3.5"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z"
              />
            </svg>
            Try rephrasing
          </button>
        </div>
      )}
    </div>
  );
};

export default ErrorCard;
