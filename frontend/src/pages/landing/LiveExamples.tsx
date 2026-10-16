import React, { useState } from 'react';
import examplesData from '../../data/examples.json';

interface ExampleItem {
  id: string;
  tab_title: string;
  question: string;
  sql: string;
  columns: string[];
  rows: (string | number)[][];
  chart: {
    type: string;
    x_key: string;
    y_key: string;
    unit: string;
  };
  explanation: string;
}

/**
 * Section 7: Live Examples.
 *
 * Characteristics:
 * - Mint panel with 36px border radius.
 * - Interactive tabs with 3 real queries loaded directly from src/data/examples.json.
 * - Displays Question, validated SQL, interactive data table, chart preview, and explanation.
 */
export function LiveExamples(): React.ReactElement {
  const examples = examplesData as ExampleItem[];
  const [activeTab, setActiveTab] = useState<number>(0);

  const current = examples[activeTab] || examples[0];

  return (
    <section id="live-examples" className="py-12 sm:py-16 px-4 sm:px-6 max-w-content mx-auto w-full">
      <div className="bg-mint/60 border border-line rounded-[36px] p-6 sm:p-10 lg:p-14 shadow-soft">
        <div className="max-w-2xl mb-8">
          <p className="text-xs font-mono uppercase tracking-wider text-mint-deep mb-2 font-bold">
            Interactive Verification
          </p>
          <h2 className="text-3xl sm:text-5xl font-serif text-espresso leading-tight">
            Live Verified Query Outputs
          </h2>
          <p className="text-base font-sans text-moss-ink/80 mt-2">
            Real execution traces evaluated against the Charminar Mart demo retail database.
          </p>
        </div>

        {/* Tab Controls */}
        <div className="flex flex-wrap gap-2 mb-8 border-b border-line/60 pb-4">
          {examples.map((item, idx) => (
            <button
              key={item.id}
              type="button"
              onClick={() => setActiveTab(idx)}
              className={`px-5 py-2.5 rounded-full text-sm font-sans font-medium transition-all ${
                activeTab === idx
                  ? 'bg-moss-ink text-oat shadow-soft'
                  : 'bg-paper/70 text-moss-ink hover:bg-paper'
              }`}
            >
              {item.tab_title}
            </button>
          ))}
        </div>

        {/* Active Example Content */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
          {/* Left Column: Question, SQL & Explanation */}
          <div className="lg:col-span-6 space-y-6">
            {/* Question */}
            <div className="bg-paper border border-line rounded-2xl p-6 shadow-soft">
              <span className="text-xs font-mono text-moss-soft uppercase block mb-1">
                Natural Language Prompt
              </span>
              <p className="text-base sm:text-lg font-serif text-espresso font-medium">
                &ldquo;{current.question}&rdquo;
              </p>
            </div>

            {/* Validated SQL */}
            <div className="bg-paper border border-line rounded-2xl p-6 shadow-soft">
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-mono text-moss-soft uppercase">
                  Generated & Validated SQL
                </span>
                <span className="text-xs font-mono text-mint-deep font-semibold">
                  Read-Only Verified
                </span>
              </div>
              <pre className="bg-oat/90 border border-line rounded-xl p-4 text-xs font-mono text-moss-ink overflow-x-auto leading-relaxed">
                <code>{current.sql}</code>
              </pre>
            </div>

            {/* Plain English Explanation */}
            <div className="bg-paper border border-line rounded-2xl p-6 shadow-soft">
              <span className="text-xs font-mono text-moss-soft uppercase block mb-2">
                Synthesized Reasoning
              </span>
              <p className="text-sm font-sans text-moss-ink leading-relaxed">
                {current.explanation}
              </p>
            </div>
          </div>

          {/* Right Column: Table & Chart Preview */}
          <div className="lg:col-span-6 space-y-6">
            {/* Data Table */}
            <div className="bg-paper border border-line rounded-2xl p-6 shadow-soft overflow-hidden">
              <span className="text-xs font-mono text-moss-soft uppercase block mb-3">
                Result Records ({current.rows.length} rows)
              </span>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs font-sans">
                  <thead>
                    <tr className="border-b border-line text-moss-soft uppercase font-mono">
                      {current.columns.map((col) => (
                        <th key={col} className="pb-2 font-medium">
                          {col}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line/60">
                    {current.rows.map((row, rIdx) => (
                      <tr key={rIdx} className="hover:bg-oat/40 transition-colors">
                        {row.map((cell, cIdx) => (
                          <td key={cIdx} className="py-2.5 font-mono text-moss-ink">
                            {typeof cell === 'number' && current.chart.unit === 'INR'
                              ? `₹${cell.toLocaleString('en-IN')}`
                              : typeof cell === 'number' && current.chart.unit === '%'
                              ? `${cell}%`
                              : cell}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Bar Chart Visualization */}
            <div className="bg-paper border border-line rounded-2xl p-6 shadow-soft">
              <span className="text-xs font-mono text-moss-soft uppercase block mb-4">
                Automated Chart Specification
              </span>
              <div className="space-y-3">
                {current.rows.map((row, idx) => {
                  const label = String(row[0]);
                  const val = Number(row[1]);
                  const maxVal = Math.max(...current.rows.map((r) => Number(r[1])));
                  const pct = Math.round((val / (maxVal || 1)) * 100);

                  return (
                    <div key={idx} className="space-y-1">
                      <div className="flex justify-between text-xs font-sans">
                        <span className="text-moss-ink font-medium">{label}</span>
                        <span className="font-mono text-moss-soft">
                          {current.chart.unit === 'INR' ? `₹${val.toLocaleString('en-IN')}` : `${val}%`}
                        </span>
                      </div>
                      <div className="h-3 w-full bg-oat rounded-full overflow-hidden">
                        <div
                          className="h-full bg-mint-deep rounded-full transition-all duration-500"
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

export default LiveExamples;
