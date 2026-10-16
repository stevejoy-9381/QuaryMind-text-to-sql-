import React from 'react';

export interface EmptyStateViewProps {
  datasourceName?: string;
  suggestedQuestions?: string[];
  onSelectQuestion: (question: string) => void;
  className?: string;
}

const DEFAULT_SUGGESTIONS: string[] = [
  'Top 5 best-selling product categories by revenue this quarter',
  'Monthly order volume trend across store vs web channels',
  'Which branch has the highest return rate and why?',
  'Average customer order value grouped by tier',
];

/**
 * Empty state rendered before any queries are sent in a conversation:
 * - Serif headline: 'What do you want to know?'
 * - 4 suggested question chips (lilac) loaded from the active datasource.
 */
export const EmptyStateView: React.FC<EmptyStateViewProps> = ({
  datasourceName = 'Charminar Mart Demo',
  suggestedQuestions = DEFAULT_SUGGESTIONS,
  onSelectQuestion,
  className = '',
}) => {
  const chips = suggestedQuestions.slice(0, 4);

  return (
    <div
      className={`flex flex-col items-center justify-center min-h-[50vh] text-center px-4 max-w-[680px] mx-auto py-12 ${className}`}
    >
      <div className="w-12 h-12 rounded-2xl bg-lilac/30 border border-lilac-deep/30 flex items-center justify-center text-lilac-deep mb-4 shadow-soft">
        <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={1.5}
            d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z"
          />
        </svg>
      </div>

      <h1 className="font-serif text-3xl sm:text-4xl text-moss-ink tracking-tight mb-2">
        What do you want to know?
      </h1>

      <p className="font-sans text-sm text-moss-soft max-w-md mb-8">
        Ask natural questions about <span className="font-medium text-moss-ink">{datasourceName}</span>.
        QueryMind writes verified SQL, runs it against your database, and visualizes the results.
      </p>

      {/* 4 Lilac Suggested Question Chips */}
      <div className="w-full grid grid-cols-1 sm:grid-cols-2 gap-3 text-left">
        {chips.map((question, idx) => (
          <button
            key={`${idx}-${question}`}
            type="button"
            onClick={() => onSelectQuestion(question)}
            className="flex items-start gap-2.5 p-3.5 rounded-2xl bg-lilac/25 border border-lilac-deep/30 hover:bg-lilac/45 hover:border-lilac-deep/60 text-moss-ink text-xs sm:text-sm font-sans transition-all duration-fast hover:scale-[1.01] shadow-xs cursor-pointer group"
          >
            <span className="w-5 h-5 rounded-full bg-paper flex items-center justify-center text-lilac-deep font-mono text-xs shrink-0 group-hover:bg-lilac-deep group-hover:text-paper transition-colors">
              {idx + 1}
            </span>
            <span className="leading-snug line-clamp-2">{question}</span>
          </button>
        ))}
      </div>
    </div>
  );
};

export default EmptyStateView;
