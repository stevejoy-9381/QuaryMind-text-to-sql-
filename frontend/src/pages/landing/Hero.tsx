import React from 'react';
import { Link } from 'react-router-dom';

/**
 * Section 2: Hero Section.
 *
 * Characteristics:
 * - Oat background with two blurred radial blobs (lilac top-left, peach bottom-right, 40% opacity).
 * - Headline 72px serif: 'Ask your data. Get answers you can trust.'
 * - Subheadline 18px moss-soft: 'QueryMind turns plain English into safe, verified SQL, then shows the table, the chart, and the reasoning.'
 * - Flare button: 'Try the live demo'
 * - Ghost button: 'See how it works'
 * - Right side floating product card (paper, 24px radius, 3 degree tilt) with chat bubble, SQL codeblock, bar chart, and mint verified badge.
 */
export function Hero(): React.ReactElement {
  const sampleBars = [
    { label: 'Banjara Hills', value: 92, amount: '₹2.8L' },
    { label: 'Indiranagar', value: 74, amount: '₹2.1L' },
    { label: 'T. Nagar', value: 65, amount: '₹1.9L' },
  ];

  return (
    <section className="relative overflow-hidden py-12 sm:py-20 lg:py-28 px-4 sm:px-6 lg:px-12 max-w-content mx-auto w-full">
      {/* Radial blurred ambient blobs */}
      <div
        className="w-96 h-96 rounded-full bg-lilac/40 blur-3xl absolute -top-16 -left-20 pointer-events-none -z-10"
        aria-hidden="true"
      />
      <div
        className="w-96 h-96 rounded-full bg-peach/40 blur-3xl absolute -bottom-20 -right-20 pointer-events-none -z-10"
        aria-hidden="true"
      />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-8 items-center">
        {/* Left Column: Headlines & CTAs */}
        <div className="lg:col-span-7 flex flex-col items-start text-left">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-paper border border-line text-xs font-mono text-moss-soft mb-6 shadow-soft">
            <span className="w-2 h-2 rounded-full bg-flare" />
            <span>AI Analytical Agent for PostgreSQL</span>
          </div>

          <h1 className="text-4xl sm:text-6xl lg:text-[72px] font-serif leading-[1.05] tracking-tight text-espresso mb-6">
            Ask your data.{' '}
            <span className="italic font-normal block sm:inline">
              Get answers you can trust.
            </span>
          </h1>

          <p className="text-lg sm:text-xl font-sans text-moss-soft leading-relaxed max-w-xl mb-8">
            QueryMind turns plain English into safe, verified SQL, then shows the table, the chart, and the reasoning.
          </p>

          <div className="flex flex-wrap items-center gap-4 w-full sm:w-auto">
            <Link
              to="/app"
              className="px-6 py-3.5 rounded-full bg-flare text-oat text-base font-sans font-medium hover:opacity-90 active:scale-[0.98] transition-all shadow-soft flex items-center justify-center gap-2"
            >
              <span>Try the live demo</span>
              <span aria-hidden="true">&rarr;</span>
            </Link>
            <a
              href="#how-it-works"
              className="px-6 py-3.5 rounded-full border border-line bg-paper/80 text-moss-ink text-base font-sans font-medium hover:bg-paper transition-all"
            >
              See how it works
            </a>
          </div>
        </div>

        {/* Right Column: Floating Product Card */}
        <div className="lg:col-span-5 flex justify-center lg:justify-end">
          <div className="w-full max-w-md bg-paper border border-line rounded-[24px] p-6 shadow-warm transform rotate-0 sm:rotate-[3deg] hover:rotate-0 transition-transform duration-500 ease-out">
            {/* Top Bar with Verified Badge */}
            <div className="flex items-center justify-between pb-4 border-b border-line mb-4">
              <div className="flex items-center gap-2">
                <span className="w-3 h-3 rounded-full bg-moss-ink" />
                <span className="text-xs font-mono font-medium text-moss-soft">retail_demo.orders</span>
              </div>
              <span className="bg-mint/80 text-mint-deep px-2.5 py-1 rounded-full text-xs font-mono font-medium inline-flex items-center gap-1.5 border border-mint">
                <span className="w-1.5 h-1.5 rounded-full bg-mint-deep" />
                Verified read-only
              </span>
            </div>

            {/* Chat Bubble: User Question */}
            <div className="mb-4">
              <p className="text-xs font-sans text-moss-soft mb-1">Question</p>
              <div className="bg-oat/70 rounded-2xl p-3.5 text-sm font-sans text-espresso font-medium border border-line/60">
                &ldquo;Which branches generated the highest revenue last quarter?&rdquo;
              </div>
            </div>

            {/* SQL CodeBlock */}
            <div className="mb-4">
              <div className="flex items-center justify-between text-xs font-mono text-moss-soft mb-1">
                <span>Validated SQL</span>
                <span className="text-mint-deep font-semibold">PASS: 0 mutations</span>
              </div>
              <pre className="bg-oat/90 border border-line rounded-xl p-3 text-[11px] font-mono text-moss-ink overflow-x-auto leading-relaxed">
                <code>{`SELECT b.name, SUM(p.amt) AS total
FROM branches b
JOIN orders o ON b.branch_id = o.branch_id
JOIN payments p ON o.order_id = p.order_id
GROUP BY 1 ORDER BY 2 DESC LIMIT 3;`}</code>
              </pre>
            </div>

            {/* Mini Visual Chart */}
            <div>
              <p className="text-xs font-sans text-moss-soft mb-2">Q3 Revenue by Branch</p>
              <div className="space-y-2">
                {sampleBars.map((bar) => (
                  <div key={bar.label} className="space-y-1">
                    <div className="flex justify-between text-xs font-sans">
                      <span className="text-moss-ink font-medium">{bar.label}</span>
                      <span className="font-mono text-moss-soft">{bar.amount}</span>
                    </div>
                    <div className="h-2 w-full bg-oat rounded-full overflow-hidden">
                      <div
                        className="h-full bg-mint-deep rounded-full transition-all duration-700"
                        style={{ width: `${bar.value}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

export default Hero;
