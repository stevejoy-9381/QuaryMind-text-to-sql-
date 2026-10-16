import React from 'react';

/**
 * Section 5: How It Works.
 *
 * Characteristics:
 * - 4 distinct cards in colours lilac, mint, peach, rose.
 * - Each card has a prominent serif numeral (1, 2, 3, 4).
 * - Step 1: Ask in plain English.
 * - Step 2: Understand: find the right tables and the business definition of each metric.
 * - Step 3: Verify: check the SQL, block anything unsafe, fix errors automatically.
 * - Step 4: Answer: table, chart, and a plain-English explanation.
 */
export function HowItWorks(): React.ReactElement {
  const steps = [
    {
      num: '1',
      colorClass: 'bg-lilac/70 border-lilac',
      numColor: 'text-lilac-deep',
      title: 'Ask in plain English.',
      description:
        'Type your business question naturally. No need to know table relationships, foreign key names, or date formats.',
    },
    {
      num: '2',
      colorClass: 'bg-mint/70 border-mint',
      numColor: 'text-mint-deep',
      title: 'Understand.',
      description:
        'Find the right tables and retrieve the exact business glossary definitions for each metric and column.',
    },
    {
      num: '3',
      colorClass: 'bg-peach/70 border-peach',
      numColor: 'text-caramel',
      title: 'Verify.',
      description:
        'Parse AST with SQLGlot, block write mutations and forbidden role columns, and repair query syntax automatically.',
    },
    {
      num: '4',
      colorClass: 'bg-rose/70 border-rose',
      numColor: 'text-danger',
      title: 'Answer.',
      description:
        'Stream the resulting data table, an automatic visualization chart, and a plain-English reasoning breakdown.',
    },
  ];

  return (
    <section id="how-it-works" className="py-12 sm:py-16 px-4 sm:px-6 max-w-content mx-auto w-full">
      <div className="text-center max-w-2xl mx-auto mb-12">
        <p className="text-xs font-mono uppercase tracking-wider text-moss-soft mb-3">
          Process Flow
        </p>
        <h2 className="text-3xl sm:text-5xl font-serif text-espresso leading-tight">
          How QueryMind Works
        </h2>
        <p className="text-base font-sans text-moss-soft mt-3">
          From conversational intent to validated execution in four disciplined steps.
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
        {steps.map((step) => (
          <div
            key={step.num}
            className={`border rounded-[36px] p-6 sm:p-8 flex flex-col justify-between shadow-soft ${step.colorClass}`}
          >
            <div>
              <span className={`block font-serif text-6xl sm:text-7xl font-bold mb-4 ${step.numColor}`}>
                {step.num}
              </span>
              <h3 className="text-xl font-serif text-espresso mb-3 font-semibold">
                {step.title}
              </h3>
              <p className="text-sm font-sans text-moss-ink/80 leading-relaxed">
                {step.description}
              </p>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}

export default HowItWorks;
