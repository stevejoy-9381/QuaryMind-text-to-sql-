import React from 'react';

interface PhilosophyPillar {
  number: string;
  title: string;
  detail: string;
}

const PILLARS: PhilosophyPillar[] = [
  {
    number: '01',
    title: 'Zero Write Surface',
    detail: 'The qm_readonly role possesses SELECT grants strictly on verified demo tables. DROP, ALTER, and INSERT privileges are revoked at the PostgreSQL engine level.',
  },
  {
    number: '02',
    title: '5-Second Statement Limit',
    detail: 'Runaway cross-joins and unindexed sequential scans are cancelled by PostgreSQL after 5000ms. Production database resources remain shielded from compute starvation.',
  },
  {
    number: '03',
    title: 'Explainable State Machine',
    detail: 'No LangChain. No LangGraph. Plain Python functions with explicit states, allowing every engineer on the team to inspect, debug, and explain each step.',
  },
  {
    number: '04',
    title: 'Rigorous Dual Isolation',
    detail: 'Operational states and history reside in querymind_app. Analytical inquiries never touch credential secrets or user access records.',
  },
];

/** Render the dark philosophy trust section in espresso background with roast cards and caramel chips. */
export function PhilosophySection(): React.ReactElement {
  return (
    <section id="philosophy" className="bg-espresso py-24 px-6 lg:px-12 text-cream">
      <div className="max-w-content mx-auto flex flex-col gap-14">
        {/* Dark Section Header */}
        <div className="max-w-2xl">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-roast/50 border border-latte/30 text-oat/85 text-xs font-sans uppercase tracking-wider mb-4">
            <span className="w-2 h-2 rounded-full bg-caramel" />
            <span>Safety Foundation</span>
          </div>
          <h2 className="font-serif text-4xl md:text-5xl font-normal text-cream leading-tight mb-4">
            Built on non-negotiable <em className="italic text-caramel">security</em> guardrails.
          </h2>
          <p className="font-sans text-base text-oat/85 leading-relaxed">
            We believe enterprise database querying must be transparent, deterministic, and fortified against hallucinated mutations.
          </p>
        </div>

        {/* Pillars Grid in roast/50 cards with latte/30 border and caramel chips */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {PILLARS.map((pillar) => (
            <div
              key={pillar.number}
              className="bg-roast/50 border border-latte/30 rounded-3xl p-8 flex flex-col justify-between gap-6 hover:border-latte/60 transition-colors shadow-warm"
            >
              <div className="flex items-center justify-between">
                {/* Caramel Number Chip (20% fill, 40% border, caramel text) */}
                <div className="w-10 h-10 rounded-xl bg-caramel/20 border border-caramel/40 text-caramel flex items-center justify-center font-mono font-bold text-sm">
                  {pillar.number}
                </div>
                <span className="text-xs font-mono text-oat/60 uppercase tracking-widest">
                  Verified Guardrail
                </span>
              </div>

              <div>
                <h3 className="font-serif text-2xl font-normal text-cream mb-3">
                  {pillar.title}
                </h3>
                <p className="font-sans text-sm text-oat/85 leading-relaxed">
                  {pillar.detail}
                </p>
              </div>

              <div className="pt-4 border-t border-latte/20 flex items-center justify-between text-xs font-sans text-oat/60">
                <span>Enforced by roles.sql</span>
                <span className="text-caramel font-semibold">Active</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

export default PhilosophySection;
