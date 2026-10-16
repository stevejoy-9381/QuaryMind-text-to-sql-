import React from 'react';
import realResults from '../../data/real-results.json';

interface AccuracyComparison {
  baseline: number | null;
  querymind: number | null;
}

interface FailureItem {
  type: string;
  count: number;
}

/**
 * Section 8: Evaluation Panel.
 *
 * Characteristics:
 * - Butter panel with 36px border radius.
 * - Reads data strictly from frontend/src/data/real-results.json.
 * - Strictly NO invented numbers: if results are null/empty, displays
 *   'Run the evals to populate this section' in moss-soft.
 * - Caption: 'Measured on our own test set. See the eval page for details.'
 */
export function EvaluationPanel(): React.ReactElement {
  const accuracy = (realResults.accuracy_comparison || {}) as AccuracyComparison;
  const failures = (realResults.failure_breakdown || []) as FailureItem[];

  const hasData =
    typeof accuracy.baseline === 'number' &&
    typeof accuracy.querymind === 'number' &&
    accuracy.baseline !== null &&
    accuracy.querymind !== null;

  return (
    <section className="py-12 sm:py-16 px-4 sm:px-6 max-w-content mx-auto w-full">
      <div className="bg-butter/60 border border-line rounded-[36px] p-8 sm:p-12 lg:p-16 shadow-soft">
        <div className="max-w-2xl mb-8">
          <p className="text-xs font-mono uppercase tracking-wider text-moss-soft mb-2">
            Deterministic Benchmarks
          </p>
          <h2 className="text-3xl sm:text-5xl font-serif text-espresso leading-tight">
            Rigorous Accuracy Evaluations
          </h2>
          <p className="text-base font-sans text-moss-soft mt-2">
            Evaluating end-to-end execution accuracy against planted database ground truths.
          </p>
        </div>

        {/* Dynamic State: Real data or mandatory placeholder */}
        {hasData ? (
          <div className="space-y-8">
            {/* Accuracy Comparison Bars */}
            <div className="bg-paper border border-line rounded-2xl p-6 sm:p-8 shadow-soft">
              <h3 className="text-lg font-serif text-espresso mb-4">
                Query Accuracy Comparison
              </h3>
              <div className="space-y-4">
                <div>
                  <div className="flex justify-between text-sm font-sans mb-1">
                    <span className="text-moss-soft">Plain-Prompt Baseline</span>
                    <span className="font-mono text-moss-ink font-semibold">
                      {accuracy.baseline}%
                    </span>
                  </div>
                  <div className="h-4 w-full bg-oat rounded-full overflow-hidden">
                    <div
                      className="h-full bg-caramel rounded-full"
                      style={{ width: `${accuracy.baseline}%` }}
                    />
                  </div>
                </div>

                <div>
                  <div className="flex justify-between text-sm font-sans mb-1">
                    <span className="text-moss-ink font-semibold">QueryMind Multi-Turn Agent</span>
                    <span className="font-mono text-moss-ink font-bold">
                      {accuracy.querymind}%
                    </span>
                  </div>
                  <div className="h-4 w-full bg-oat rounded-full overflow-hidden">
                    <div
                      className="h-full bg-mint-deep rounded-full"
                      style={{ width: `${accuracy.querymind}%` }}
                    />
                  </div>
                </div>
              </div>
            </div>

            {/* Failure Breakdown */}
            {failures.length > 0 && (
              <div className="bg-paper border border-line rounded-2xl p-6 sm:p-8 shadow-soft">
                <h3 className="text-lg font-serif text-espresso mb-4">
                  Failure Breakdown by Category
                </h3>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  {failures.map((f) => (
                    <div key={f.type} className="p-4 bg-oat/50 rounded-xl border border-line">
                      <span className="text-xs font-mono text-moss-soft uppercase block">
                        {f.type}
                      </span>
                      <span className="text-2xl font-serif text-espresso font-bold">
                        {f.count}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        ) : (
          <div className="bg-paper border border-line rounded-2xl p-12 text-center shadow-soft">
            <p className="text-moss-soft font-sans text-sm font-medium">
              Run the evals to populate this section
            </p>
          </div>
        )}

        {/* Mandatory Caption */}
        <p className="text-xs font-sans text-moss-soft mt-6 text-center sm:text-left">
          Measured on our own test set. See the eval page for details.
        </p>
      </div>
    </section>
  );
}

export default EvaluationPanel;
