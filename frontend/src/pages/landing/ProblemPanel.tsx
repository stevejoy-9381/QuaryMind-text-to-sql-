import React from 'react';

/**
 * Section 4: Problem Panel.
 *
 * Characteristics:
 * - Butter panel with 36px border radius.
 * - Headline: 'Data answers should not wait in a queue.'
 * - Three paper cards detailing bottlenecks:
 *   1. 'Managers wait for analysts'
 *   2. 'Dashboards cannot answer new questions'
 *   3. 'Raw AI-to-SQL tools can be unsafe'
 * - Strictly NO invented numbers.
 */
export function ProblemPanel(): React.ReactElement {
  const problems = [
    {
      title: 'Managers wait for analysts',
      description:
        'Product and commercial leaders submit ticketing requests for simple dimensional cuts, stalling critical business decisions while data teams drown in backlog.',
    },
    {
      title: 'Dashboards cannot answer new questions',
      description:
        'Static BI dashboards only display metrics the creator pre-configured. The moment a follow-up or root-cause question arises, users hit a dead end.',
    },
    {
      title: 'Raw AI-to-SQL tools can be unsafe',
      description:
        'Generic LLM prompts generate hallucinated table names, execute dangerous mutations without read-only enforcement, and leak restricted columns.',
    },
  ];

  return (
    <section className="py-10 px-4 sm:px-6 max-w-content mx-auto w-full">
      <div className="bg-butter/60 border border-line rounded-[36px] p-8 sm:p-12 lg:p-16 shadow-soft">
        <div className="max-w-2xl mb-10">
          <p className="text-xs font-mono uppercase tracking-wider text-moss-soft mb-3">
            The Bottleneck
          </p>
          <h2 className="text-3xl sm:text-5xl font-serif text-espresso leading-tight">
            Data answers should not wait in a queue.
          </h2>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {problems.map((prob) => (
            <div
              key={prob.title}
              className="bg-paper border border-line rounded-2xl p-6 sm:p-8 shadow-soft flex flex-col justify-between"
            >
              <div>
                <h3 className="text-xl font-serif text-espresso mb-3 leading-snug">
                  {prob.title}
                </h3>
                <p className="text-sm font-sans text-moss-soft leading-relaxed">
                  {prob.description}
                </p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

export default ProblemPanel;
