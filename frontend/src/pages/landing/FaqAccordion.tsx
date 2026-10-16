import React, { useState } from 'react';

interface FaqItem {
  question: string;
  answer: string;
}

/**
 * Section 11: FAQ Accordion.
 *
 * Characteristics:
 * - Built with individual paper cards.
 * - Interactive accordion with smooth reveal.
 * - Answers the 6 mandatory questions:
 *   1. Is it safe for my database?
 *   2. Can it change my data?
 *   3. What if it gets the SQL wrong?
 *   4. Which databases work?
 *   5. How is accuracy measured?
 *   6. Who can see what?
 */
export function FaqAccordion(): React.ReactElement {
  const [openIndex, setOpenIndex] = useState<number | null>(0);

  const faqs: FaqItem[] = [
    {
      question: 'Is it safe for my database?',
      answer:
        'Yes. All connections must use dedicated read-only credentials. In addition, the executor sets "SET TRANSACTION READ ONLY", enforces a 5000ms statement timeout, caps output rows to 1000, and executes an explicit ROLLBACK after every query.',
    },
    {
      question: 'Can it change my data?',
      answer:
        'No. Write operations (INSERT, UPDATE, DELETE, DROP, ALTER, TRUNCATE) are rejected at two distinct levels: first at AST syntax validation via SQLGlot, and second at the database engine level via the restricted PostgreSQL read-only role.',
    },
    {
      question: 'What if it gets the SQL wrong?',
      answer:
        'QueryMind features an automated 3-turn self-correction repair loop. When a query returns a database execution error, the agent feeds the compiler diagnostic message back into the model to fix column names, table aliases, or syntax.',
    },
    {
      question: 'Which databases work?',
      answer:
        'QueryMind is built specifically for PostgreSQL (versions 14, 15, and 16). You can explore our pre-populated Charminar Mart demo retail database or connect any reachable read-only PostgreSQL instance.',
    },
    {
      question: 'How is accuracy measured?',
      answer:
        'Accuracy is evaluated deterministically against planted facts and ground-truth queries (such as verified branch revenues and category stockout records) rather than subjective LLM self-evaluations.',
    },
    {
      question: 'Who can see what?',
      answer:
        'QueryMind enforces role-based access control. Administrators see all schema tables and columns; analysts see operational metrics with customer PII (email and phone) masked; viewers see aggregated merchandise and sales records.',
    },
  ];

  const toggle = (idx: number) => {
    setOpenIndex((prev) => (prev === idx ? null : idx));
  };

  return (
    <section id="faq" className="py-12 sm:py-16 px-4 sm:px-6 max-w-content mx-auto w-full">
      <div className="text-center max-w-2xl mx-auto mb-12">
        <p className="text-xs font-mono uppercase tracking-wider text-moss-soft mb-2">
          Frequently Answered
        </p>
        <h2 className="text-3xl sm:text-5xl font-serif text-espresso leading-tight">
          Common Questions & Safety Guarantees
        </h2>
      </div>

      <div className="max-w-3xl mx-auto space-y-4">
        {faqs.map((faq, idx) => {
          const isOpen = openIndex === idx;
          return (
            <div
              key={faq.question}
              className="bg-paper border border-line rounded-2xl shadow-soft overflow-hidden transition-all"
            >
              <button
                type="button"
                onClick={() => toggle(idx)}
                className="w-full text-left p-5 sm:p-6 flex items-center justify-between gap-4 font-serif text-lg sm:text-xl text-espresso font-medium focus:outline-none"
                aria-expanded={isOpen}
              >
                <span>{faq.question}</span>
                <span
                  className={`w-6 h-6 rounded-full bg-oat flex items-center justify-center font-mono text-sm text-moss-ink transition-transform duration-200 flex-shrink-0 ${
                    isOpen ? 'rotate-180' : ''
                  }`}
                  aria-hidden="true"
                >
                  {isOpen ? '−' : '+'}
                </span>
              </button>

              {isOpen && (
                <div className="px-5 sm:px-6 pb-6 pt-1 text-sm font-sans text-moss-soft leading-relaxed border-t border-line/40">
                  {faq.answer}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}

export default FaqAccordion;
