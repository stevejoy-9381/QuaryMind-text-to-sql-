import React from 'react';

interface FeatureCard {
  title: string;
  sentence: string;
  whoUsesIt: string;
  dotColor: string; // Tailwind class
  tintClass: string;
}

/**
 * Section 6: Feature Grid.
 *
 * Characteristics:
 * - 12 cards arranged in 3 columns.
 * - Each card has its meaning colour dot and subtle tint.
 * - Displays Title, one sentence, and small label 'Who uses it'.
 */
export function FeatureGrid(): React.ReactElement {
  const features: FeatureCard[] = [
    {
      title: 'Natural language questions',
      sentence: 'Translates conversational English queries into accurate, multi-table SQL queries.',
      whoUsesIt: 'Business executives & product managers',
      dotColor: 'bg-lilac',
      tintClass: 'hover:border-lilac/80',
    },
    {
      title: 'Schema-aware retrieval',
      sentence: 'Indexes domain tables and business metrics with semantic embeddings for context assembly.',
      whoUsesIt: 'Data analysts & engineers',
      dotColor: 'bg-lilac',
      tintClass: 'hover:border-lilac/80',
    },
    {
      title: 'Self-correcting queries',
      sentence: 'Catches syntax errors and joins issues, automatically executing repairs within a 3-turn loop.',
      whoUsesIt: 'Autonomous agents & workflows',
      dotColor: 'bg-lilac',
      tintClass: 'hover:border-lilac/80',
    },
    {
      title: 'Why-analysis across several queries',
      sentence: 'Runs deterministic multi-query investigations to uncover root causes behind business anomalies.',
      whoUsesIt: 'Strategy & operations leads',
      dotColor: 'bg-lilac',
      tintClass: 'hover:border-lilac/80',
    },
    {
      title: 'Clarifying questions',
      sentence: 'Pauses execution to ask targeted multiple-choice questions when metrics or filters are ambiguous.',
      whoUsesIt: 'Cross-functional teammates',
      dotColor: 'bg-lilac',
      tintClass: 'hover:border-lilac/80',
    },
    {
      title: 'Auto charts',
      sentence: 'Generates Vega-Lite and Recharts specifications automatically tailored to the returned row dimensions.',
      whoUsesIt: 'Report builders & managers',
      dotColor: 'bg-mint',
      tintClass: 'hover:border-mint/80',
    },
    {
      title: 'Explain the SQL',
      sentence: 'Provides numbered, non-technical breakdowns of every join, filter, and aggregation used.',
      whoUsesIt: 'Compliance auditors & non-technical users',
      dotColor: 'bg-mint',
      tintClass: 'hover:border-mint/80',
    },
    {
      title: 'Query history and saved questions',
      sentence: 'Persists user execution runs and allows pinning key questions to re-execute with a single click.',
      whoUsesIt: 'Recurring dashboard operators',
      dotColor: 'bg-peach',
      tintClass: 'hover:border-peach/80',
    },
    {
      title: 'Export and share links',
      sentence: 'Streams Excel-compatible UTF-8 BOM CSV files and generates secure 7-day read-only shareable links.',
      whoUsesIt: 'Stakeholders & clients',
      dotColor: 'bg-peach',
      tintClass: 'hover:border-peach/80',
    },
    {
      title: 'Role-based access',
      sentence: 'Enforces table and column visibility restrictions at code validation, hiding PII from unauthorized roles.',
      whoUsesIt: 'Security administrators',
      dotColor: 'bg-rose',
      tintClass: 'hover:border-rose/80',
    },
    {
      title: 'Guardrails and red-team tested',
      sentence: 'Hardened against prompt injections, SQL exfiltration, comment tricks, and write mutation attempts.',
      whoUsesIt: 'InfoSec officers',
      dotColor: 'bg-rose',
      tintClass: 'hover:border-rose/80',
    },
    {
      title: 'Eval and observability dashboards',
      sentence: 'Continuous evaluation benchmarks tracking token latency, execution accuracy, and cache efficiency.',
      whoUsesIt: 'Platform & ML engineering leads',
      dotColor: 'bg-butter',
      tintClass: 'hover:border-butter/80',
    },
  ];

  return (
    <section id="features" className="py-12 sm:py-16 px-4 sm:px-6 max-w-content mx-auto w-full">
      <div className="text-center max-w-2xl mx-auto mb-12">
        <p className="text-xs font-mono uppercase tracking-wider text-moss-soft mb-3">
          Comprehensive Capabilities
        </p>
        <h2 className="text-3xl sm:text-5xl font-serif text-espresso leading-tight">
          Engineered for Rigorous Production Use
        </h2>
        <p className="text-base font-sans text-moss-soft mt-3">
          Every layer operates under strict safety limits, semantic awareness, and role enforcement.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {features.map((feat) => (
          <div
            key={feat.title}
            className={`bg-paper border border-line rounded-2xl p-6 sm:p-7 shadow-soft flex flex-col justify-between transition-all duration-200 card-lift ${feat.tintClass}`}
          >
            <div>
              <div className="flex items-center gap-2 mb-3">
                <span className={`w-2.5 h-2.5 rounded-full ${feat.dotColor} border border-espresso/15`} />
                <h3 className="text-lg font-serif text-espresso font-semibold leading-snug">
                  {feat.title}
                </h3>
              </div>
              <p className="text-sm font-sans text-moss-soft leading-relaxed mb-6">
                {feat.sentence}
              </p>
            </div>

            <div className="pt-4 border-t border-line/60 flex items-center justify-between text-xs font-sans">
              <span className="text-moss-soft uppercase tracking-wider text-[10px] font-mono">
                Who uses it:
              </span>
              <span className="text-moss-ink font-medium">{feat.whoUsesIt}</span>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}

export default FeatureGrid;
