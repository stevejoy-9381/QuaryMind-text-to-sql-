import React, { useState, useMemo } from 'react';
import type { EvalQuestion } from './types';
import { Badge } from '../ui/Badge';

export interface EvalQuestionsTableProps {
  questions: EvalQuestion[];
}

/**
 * Filterable benchmark questions table with interactive row inspection
 * displaying expected SQL side-by-side with generated SQL.
 */
export function EvalQuestionsTable({ questions }: EvalQuestionsTableProps): React.ReactElement {
  const [selectedFailureFilter, setSelectedFailureFilter] = useState<string>('all');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [selectedQuestion, setSelectedQuestion] = useState<EvalQuestion | null>(questions[13] || questions[0] || null);

  const filteredQuestions = useMemo(() => {
    return questions.filter((q) => {
      // 1. Failure type filter
      if (selectedFailureFilter !== 'all') {
        if (selectedFailureFilter === 'passed') {
          if (q.error_type !== 'none') return false;
        } else if (q.error_type.toLowerCase() !== selectedFailureFilter.toLowerCase()) {
          return false;
        }
      }

      // 2. Search query filter
      if (searchQuery.trim()) {
        const query = searchQuery.toLowerCase();
        return (
          q.question.toLowerCase().includes(query) ||
          q.generated_sql.toLowerCase().includes(query) ||
          (q.error_message && q.error_message.toLowerCase().includes(query))
        );
      }

      return true;
    });
  }, [questions, selectedFailureFilter, searchQuery]);

  return (
    <div className="space-y-4">
      {/* Table Controls: Search & Failure Filter */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h3 className="font-heading text-lg text-moss-ink">Benchmark Evaluation Questions</h3>
          <p className="text-xs font-sans text-moss-soft">
            Click any row to inspect generated SQL against expected ground truth SQL.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* Search Input */}
          <input
            type="text"
            placeholder="Search questions or SQL..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="text-xs font-sans px-3 py-1.5 rounded-input bg-paper border border-line text-moss-ink placeholder-moss-soft focus:outline-none focus:ring-1 focus:ring-warning w-48 sm:w-60"
            aria-label="Filter questions"
          />

          {/* Failure Type Filter Dropdown */}
          <select
            value={selectedFailureFilter}
            onChange={(e) => setSelectedFailureFilter(e.target.value)}
            className="text-xs font-sans px-3 py-1.5 rounded-input bg-paper border border-line text-moss-ink focus:outline-none focus:ring-1 focus:ring-warning cursor-pointer"
            aria-label="Filter by failure category"
          >
            <option value="all">All Questions ({questions.length})</option>
            <option value="passed">Passed Only ({questions.filter((q) => q.error_type === 'none').length})</option>
            <option value="wrong table">Wrong Table</option>
            <option value="wrong join">Wrong Join</option>
            <option value="wrong filter">Wrong Filter</option>
            <option value="bad aggregation">Bad Aggregation</option>
            <option value="timeout">Timeout</option>
            <option value="refused">Refused by Security</option>
          </select>
        </div>
      </div>

      {/* Main Questions Table */}
      <div className="w-full overflow-x-auto rounded-card border border-line bg-paper shadow-soft">
        <table className="w-full text-left text-sm font-sans border-collapse">
          <thead className="bg-oat border-b border-line text-xs uppercase font-medium text-moss-soft">
            <tr>
              <th className="px-4 py-3 w-12 text-center">#</th>
              <th className="px-4 py-3 min-w-[260px]">Benchmark Question</th>
              <th className="px-4 py-3 text-center">Expected</th>
              <th className="px-4 py-3 text-center">Actual</th>
              <th className="px-4 py-3">Failure Category</th>
              <th className="px-4 py-3 min-w-[200px]">Generated SQL Snippet</th>
              <th className="px-4 py-3 text-right">Latency</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {filteredQuestions.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center text-moss-soft text-xs">
                  No benchmark questions match the current filters.
                </td>
              </tr>
            ) : (
              filteredQuestions.map((q) => {
                const isSelected = selectedQuestion?.id === q.id;

                return (
                  <tr
                    key={q.id}
                    onClick={() => setSelectedQuestion(q)}
                    className={`cursor-pointer transition-colors ${
                      isSelected ? 'bg-butter/25' : 'hover:bg-oat/40'
                    }`}
                  >
                    <td className="px-4 py-3 text-center text-xs font-mono text-moss-soft">
                      {q.id}
                    </td>

                    <td className="px-4 py-3 text-xs text-moss-ink font-medium max-w-sm">
                      <p className="line-clamp-2">{q.question}</p>
                      {q.error_message && (
                        <p className="text-[11px] text-danger mt-1 line-clamp-1 italic font-sans">
                          {q.error_message}
                        </p>
                      )}
                    </td>

                    <td className="px-4 py-3 text-center">
                      <Badge variant={q.expected_status === 'pass' ? 'success' : 'danger'}>
                        {q.expected_status}
                      </Badge>
                    </td>

                    <td className="px-4 py-3 text-center">
                      <Badge variant={q.actual_status === 'pass' ? 'success' : 'danger'}>
                        {q.actual_status}
                      </Badge>
                    </td>

                    <td className="px-4 py-3 text-xs">
                      {q.error_type === 'none' ? (
                        <span className="text-mint-deep font-mono text-[11px] font-semibold">
                          ✓ passed
                        </span>
                      ) : (
                        <span className="px-2 py-0.5 rounded text-[11px] font-mono font-semibold bg-rose/40 text-danger border border-rose/30">
                          {q.error_type}
                        </span>
                      )}
                    </td>

                    <td className="px-4 py-3 text-xs font-mono text-moss-soft max-w-xs truncate">
                      {q.generated_sql}
                    </td>

                    <td className="px-4 py-3 text-right font-mono text-xs text-moss-soft">
                      {q.latency_ms}ms
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Selected Row Side-by-Side SQL Comparison Inspector */}
      {selectedQuestion && (
        <div
          role="region"
          aria-label="SQL Diff Inspector"
          className="p-6 rounded-card bg-paper border border-line shadow-soft space-y-4 animate-fade-in"
        >
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-3 border-b border-line">
            <div>
              <div className="flex items-center gap-2">
                <span className="text-xs font-mono font-bold uppercase text-moss-soft">
                  Question #{selectedQuestion.id} Inspection:
                </span>
                <Badge
                  variant={selectedQuestion.is_correct ? 'success' : 'danger'}
                  dot
                >
                  {selectedQuestion.is_correct ? 'Execution Verified' : `Failed: ${selectedQuestion.error_type}`}
                </Badge>
              </div>
              <h4 className="font-sans font-semibold text-base text-moss-ink mt-1">
                "{selectedQuestion.question}"
              </h4>
            </div>

            <div className="flex items-center gap-3 text-xs font-mono text-moss-soft">
              <span>Latency: <strong className="text-moss-ink">{selectedQuestion.latency_ms}ms</strong></span>
              <span>Cost: <strong className="text-moss-ink">${selectedQuestion.cost_usd.toFixed(4)}</strong></span>
            </div>
          </div>

          {/* Failure message callout if present */}
          {selectedQuestion.error_message && (
            <div className="p-3 rounded-card bg-rose/20 border border-danger/20 text-xs font-sans text-danger space-y-1">
              <span className="font-semibold uppercase tracking-wider text-[10px] font-mono">
                Error Details ({selectedQuestion.error_type}):
              </span>
              <p>{selectedQuestion.error_message}</p>
            </div>
          )}

          {/* Side-by-Side Expected vs Generated SQL */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {/* Left: Expected Ground Truth SQL */}
            <div className="space-y-2">
              <div className="flex items-center justify-between text-xs font-mono uppercase text-mint-deep font-semibold">
                <span className="flex items-center gap-1.5">
                  <span>✓</span> Expected Ground Truth SQL
                </span>
                <span className="text-[10px] text-moss-soft font-sans">Human Verified</span>
              </div>
              <pre className="p-3.5 rounded-input bg-oat/50 border border-line text-xs font-mono text-moss-ink overflow-x-auto whitespace-pre-wrap leading-relaxed max-h-56">
                {selectedQuestion.expected_sql}
              </pre>
            </div>

            {/* Right: Generated Agent SQL */}
            <div className="space-y-2">
              <div className="flex items-center justify-between text-xs font-mono uppercase text-moss-ink font-semibold">
                <span className="flex items-center gap-1.5">
                  <span>⚡</span> Generated Agent SQL
                </span>
                <span className="text-[10px] text-moss-soft font-sans">Model Output</span>
              </div>
              <pre
                className={`p-3.5 rounded-input border text-xs font-mono overflow-x-auto whitespace-pre-wrap leading-relaxed max-h-56 ${
                  selectedQuestion.is_correct
                    ? 'bg-oat/50 border-line text-moss-ink'
                    : 'bg-rose/10 border-danger/30 text-danger'
                }`}
              >
                {selectedQuestion.generated_sql}
              </pre>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default EvalQuestionsTable;
