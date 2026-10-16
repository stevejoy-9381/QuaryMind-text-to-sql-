import React from 'react';
import { Link } from 'react-router-dom';

/**
 * Section 12: Final Call To Action.
 *
 * Characteristics:
 * - Moss-ink panel with 36px border radius.
 * - Oat text.
 * - Headline: 'Stop waiting for the report.'
 * - Flare button: 'Try the live demo' (links to /app).
 */
export function FinalCta(): React.ReactElement {
  return (
    <section className="py-12 sm:py-20 px-4 sm:px-6 max-w-content mx-auto w-full">
      <div className="bg-moss-ink text-oat border border-line/20 rounded-[36px] p-10 sm:p-16 lg:p-20 text-center shadow-warm flex flex-col items-center justify-center relative overflow-hidden">
        {/* Subtle background glow */}
        <div
          className="w-72 h-72 rounded-full bg-flare/10 blur-3xl absolute -bottom-16 -right-16 pointer-events-none"
          aria-hidden="true"
        />

        <p className="text-xs font-mono uppercase tracking-wider text-oat/60 mb-3">
          Get Started in Seconds
        </p>

        <h2 className="text-3xl sm:text-5xl lg:text-6xl font-serif text-oat leading-tight mb-6 max-w-2xl">
          Stop waiting for the report.
        </h2>

        <p className="text-base sm:text-lg font-sans text-oat/80 max-w-xl mb-8 leading-relaxed">
          Ask questions in natural English and get validated, reproducible answers directly from your PostgreSQL data.
        </p>

        <Link
          to="/app"
          className="px-8 py-4 rounded-full bg-flare text-oat text-base font-sans font-medium hover:opacity-90 active:scale-[0.98] transition-all shadow-soft inline-flex items-center gap-2.5"
        >
          <span>Try the live demo</span>
          <span aria-hidden="true">&rarr;</span>
        </Link>
      </div>
    </section>
  );
}

export default FinalCta;
