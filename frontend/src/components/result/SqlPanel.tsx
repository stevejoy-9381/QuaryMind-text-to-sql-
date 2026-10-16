import React, { useState } from 'react';
import { apiPost } from '../../lib/api';

export interface SqlPanelProps {
  sql: string;
  initialExplanation?: string;
  className?: string;
}

interface ExplainResponse {
  sql: string;
  explanation: string;
}

/** Tokenize and format SQL syntax using only Oat Studio palette colours */
function highlightSql(sql: string): React.ReactNode[] {
  const lines = sql.split('\n');

  return lines.map((line, lineIdx) => {
    // Check for comment
    const commentIdx = line.indexOf('--');
    let codePart = line;
    let commentPart = '';
    if (commentIdx !== -1) {
      codePart = line.substring(0, commentIdx);
      commentPart = line.substring(commentIdx);
    }

    // Tokenize codePart into keywords, strings, functions, identifiers
    // Regex matching strings, keywords, numbers, or words
    const regex = /('(?:''|[^'])*'|\b(?:SELECT|FROM|WHERE|JOIN|LEFT\s+JOIN|RIGHT\s+JOIN|INNER\s+JOIN|OUTER\s+JOIN|CROSS\s+JOIN|ON|GROUP\s+BY|ORDER\s+BY|HAVING|LIMIT|OFFSET|UNION\s+ALL|UNION|INTERSECT|EXCEPT|AND|OR|NOT|IN|IS|NULL|AS|ASC|DESC|CASE|WHEN|THEN|ELSE|END|DISTINCT|BETWEEN|LIKE|ILIKE)\b|\b(?:SUM|COUNT|AVG|MAX|MIN|COALESCE|ROUND|DATE_TRUNC|EXTRACT|NOW|CONCAT|UPPER|LOWER)\b|\b\d+(?:\.\d+)?\b|[a-zA-Z_][a-zA-Z0-9_]*|[^\s\w]|\s+)/gi;

    const tokens: React.ReactNode[] = [];
    let match: RegExpExecArray | null;

    while ((match = regex.exec(codePart)) !== null) {
      const token = match[0];
      const upper = token.toUpperCase();

      if (token.startsWith("'")) {
        // String literal -> flare
        tokens.push(
          <span key={`str-${match.index}`} className="text-flare">
            {token}
          </span>
        );
      } else if (
        [
          'SELECT', 'FROM', 'WHERE', 'JOIN', 'LEFT JOIN', 'RIGHT JOIN',
          'INNER JOIN', 'OUTER JOIN', 'CROSS JOIN', 'ON', 'GROUP BY',
          'ORDER BY', 'HAVING', 'LIMIT', 'OFFSET', 'UNION ALL', 'UNION',
          'INTERSECT', 'EXCEPT', 'AND', 'OR', 'NOT', 'IN', 'IS', 'NULL',
          'AS', 'ASC', 'DESC', 'CASE', 'WHEN', 'THEN', 'ELSE', 'END',
          'DISTINCT', 'BETWEEN', 'LIKE', 'ILIKE',
        ].includes(upper)
      ) {
        // SQL Keywords -> lilac-deep
        tokens.push(
          <span key={`kw-${match.index}`} className="text-lilac-deep font-semibold">
            {token}
          </span>
        );
      } else if (
        [
          'SUM', 'COUNT', 'AVG', 'MAX', 'MIN', 'COALESCE', 'ROUND',
          'DATE_TRUNC', 'EXTRACT', 'NOW', 'CONCAT', 'UPPER', 'LOWER',
        ].includes(upper)
      ) {
        // Aggregates and Functions -> mint-deep
        tokens.push(
          <span key={`fn-${match.index}`} className="text-mint-deep font-medium">
            {token}
          </span>
        );
      } else if (/^\d+(?:\.\d+)?$/.test(token)) {
        // Numeric constant -> butter-dark
        tokens.push(
          <span key={`num-${match.index}`} className="text-butter-dark font-medium">
            {token}
          </span>
        );
      } else {
        // General identifiers & punctuation -> moss-ink
        tokens.push(
          <span key={`id-${match.index}`} className="text-moss-ink">
            {token}
          </span>
        );
      }
    }

    return (
      <div key={`line-${lineIdx}`} className="leading-relaxed whitespace-pre font-mono">
        {tokens}
        {commentPart && (
          <span className="text-moss-soft italic">{commentPart}</span>
        )}
      </div>
    );
  });
}

/**
 * SqlPanel:
 * - CodeBlock with syntax colouring using only palette colours
 * - Copy button
 * - 'Explain this SQL' button that calls /chat/explain-sql and displays numbered steps below
 */
export const SqlPanel: React.FC<SqlPanelProps> = ({
  sql,
  initialExplanation,
  className = '',
}) => {
  const [copied, setCopied] = useState<boolean>(false);
  const [isExplaining, setIsExplaining] = useState<boolean>(false);
  const [explanation, setExplanation] = useState<string | null>(initialExplanation || null);
  const [explainError, setExplainError] = useState<string | null>(null);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(sql);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Fallback
    }
  };

  const handleExplain = async () => {
    if (isExplaining) return;
    setIsExplaining(true);
    setExplainError(null);
    try {
      const res = await apiPost<ExplainResponse>('/chat/explain-sql', { sql });
      setExplanation(res.explanation);
    } catch (err: any) {
      setExplainError(err.message || 'Failed to generate SQL explanation');
    } finally {
      setIsExplaining(false);
    }
  };

  // Parse explanation into numbered steps
  const explanationSteps = explanation
    ? explanation
        .split('\n')
        .map((line) => line.trim())
        .filter((line) => line.length > 0)
    : [];

  return (
    <div className={`w-full flex flex-col gap-4 ${className}`}>
      {/* Code Block Container with Palette Colours */}
      <div className="rounded-2xl border border-line bg-paper overflow-hidden shadow-soft">
        {/* Top Action Bar */}
        <div className="flex items-center justify-between px-4 py-2.5 bg-oat/50 border-b border-line text-xs font-sans">
          <div className="flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-mint-deep" />
            <span className="font-mono font-medium uppercase tracking-wider text-moss-soft text-[11px]">
              PostgreSQL Query
            </span>
          </div>

          <div className="flex items-center gap-2">
            {/* Copy Button */}
            <button
              type="button"
              onClick={handleCopy}
              className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full border border-line bg-paper text-moss-ink hover:bg-oat transition-colors cursor-pointer text-xs"
              aria-label="Copy SQL"
            >
              {copied ? (
                <>
                  <span className="text-mint-deep font-bold">✓</span>
                  <span>Copied</span>
                </>
              ) : (
                <>
                  <svg className="w-3.5 h-3.5 text-moss-soft" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z" />
                  </svg>
                  <span>Copy SQL</span>
                </>
              )}
            </button>

            {/* Explain this SQL Button */}
            <button
              type="button"
              onClick={handleExplain}
              disabled={isExplaining}
              className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full border transition-all text-xs font-medium cursor-pointer ${
                isExplaining
                  ? 'bg-oat text-moss-soft border-line cursor-not-allowed'
                  : 'bg-lilac text-moss-ink border-lilac-deep/30 hover:bg-lilac/70 shadow-xs'
              }`}
            >
              {isExplaining ? (
                <>
                  <span className="w-2.5 h-2.5 rounded-full border-2 border-lilac-deep border-t-transparent animate-spin" />
                  <span>Explaining...</span>
                </>
              ) : (
                <>
                  <span>✦</span>
                  <span>Explain this SQL</span>
                </>
              )}
            </button>
          </div>
        </div>

        {/* Syntax-Colored SQL Area */}
        <div className="p-4 overflow-x-auto text-xs font-mono bg-paper max-h-72">
          {highlightSql(sql)}
        </div>
      </div>

      {/* Error state if explain-sql failed */}
      {explainError && (
        <div className="p-3 bg-rose/20 border border-danger/30 rounded-xl text-xs text-danger">
          <span className="font-semibold">Explanation Error: </span>
          {explainError}
        </div>
      )}

      {/* Numbered Steps Explanation Box */}
      {explanation && (
        <div className="bg-oat/40 border border-line/70 rounded-2xl p-5 shadow-soft space-y-3">
          <div className="flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-lilac-deep" />
            <h5 className="font-heading text-base font-normal text-moss-ink">
              SQL Explanation
            </h5>
          </div>

          <ol className="space-y-2 text-xs sm:text-sm font-sans text-moss-ink">
            {explanationSteps.map((stepLine, idx) => {
              // Strip existing "1. ", "2. ", etc. if already numbered
              const cleanedText = stepLine.replace(/^\d+[\.\)]\s*/, '');
              return (
                <li key={`step-${idx}`} className="flex items-start gap-2.5">
                  <span className="w-5 h-5 rounded-full bg-paper border border-line flex items-center justify-center font-mono text-[11px] font-semibold text-lilac-deep shrink-0">
                    {idx + 1}
                  </span>
                  <span className="pt-0.5 leading-relaxed text-moss-ink">
                    {cleanedText}
                  </span>
                </li>
              );
            })}
          </ol>
        </div>
      )}
    </div>
  );
};

export default SqlPanel;
