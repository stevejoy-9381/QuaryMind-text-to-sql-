import React from 'react';

/**
 * Section 10: Architecture Strip.
 *
 * Characteristics:
 * - Simple boxes with connecting arrows built strictly with CSS.
 * - Sequence: Question -> Router -> Retriever -> Generator -> Validator -> Executor -> Explainer.
 * - Lilac boxes with moss-ink arrows.
 */
export function ArchitectureStrip(): React.ReactElement {
  const pipelineSteps = [
    { title: 'Question', desc: 'Natural English' },
    { title: 'Router', desc: 'Pre-check & Ambiguity' },
    { title: 'Retriever', desc: 'Glossary & Schema' },
    { title: 'Generator', desc: 'Structured SQL' },
    { title: 'Validator', desc: 'AST & Role Guard' },
    { title: 'Executor', desc: 'Read-only Engine' },
    { title: 'Explainer', desc: 'Table, Chart & Reasoning' },
  ];

  return (
    <section className="py-12 sm:py-16 px-4 sm:px-6 max-w-content mx-auto w-full">
      <div className="text-center max-w-2xl mx-auto mb-10">
        <p className="text-xs font-mono uppercase tracking-wider text-moss-soft mb-2">
          Execution Pipeline
        </p>
        <h2 className="text-3xl sm:text-5xl font-serif text-espresso leading-tight">
          How Queries Flow Safely
        </h2>
        <p className="text-sm font-sans text-moss-soft mt-2">
          Every request traverses a verified chain before touching the database.
        </p>
      </div>

      {/* Responsive Horizontal / Wrapped Architecture Flow */}
      <div className="flex flex-wrap items-center justify-center gap-3 sm:gap-4">
        {pipelineSteps.map((step, idx) => (
          <React.Fragment key={step.title}>
            {/* Box */}
            <div className="bg-lilac border border-lilac-deep/20 rounded-2xl p-4 sm:p-5 shadow-soft min-w-[130px] sm:min-w-[145px] text-center transition-transform hover:-translate-y-1">
              <span className="block text-sm sm:text-base font-mono font-bold text-moss-ink mb-1">
                {step.title}
              </span>
              <span className="block text-[11px] font-sans text-moss-soft leading-tight">
                {step.desc}
              </span>
            </div>

            {/* Connecting Arrow (unless last) */}
            {idx < pipelineSteps.length - 1 && (
              <span
                className="text-moss-ink font-bold text-lg sm:text-xl select-none"
                aria-hidden="true"
              >
                &rarr;
              </span>
            )}
          </React.Fragment>
        ))}
      </div>
    </section>
  );
}

export default ArchitectureStrip;
