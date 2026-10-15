import React from 'react';

interface FeatureCard {
  title: string;
  category: string;
  description: string;
  tag: string;
}

const FEATURES: FeatureCard[] = [
  {
    category: 'SQL Safety',
    title: 'sqlglot AST Verification',
    description: 'Every generated query is parsed into an abstract syntax tree. Write operations, drop commands, and unbounded scans are rejected at compile time.',
    tag: 'Strict Gate',
  },
  {
    category: 'Architecture',
    title: 'Dual Database Isolation',
    description: 'Application states and evaluations live in querymind_app. Customer queries connect exclusively to retail_demo through a restricted qm_readonly role.',
    tag: 'Zero Overlap',
  },
  {
    category: 'Agent Execution',
    title: 'Explicit State Machine',
    description: 'Built in plain, deterministic Python without black-box framework abstractions. Teammates can trace and explain every transition and error handler.',
    tag: 'Plain Python',
  },
  {
    category: 'Semantic Engine',
    title: 'FAISS Vector Cache',
    description: 'Queries are mapped through all-MiniLM-L6-v2 embeddings to surface matching schema contexts and pre-validated templates in sub-millisecond retrieval.',
    tag: 'Local Vector',
  },
  {
    category: 'Streaming Protocol',
    title: 'Server-Sent Events (SSE)',
    description: 'Follow token generation, AST validation events, and database query executions in a live stream with clear status progression.',
    tag: 'Low Latency',
  },
  {
    category: 'Observability',
    title: 'Langfuse & Native Tracing',
    description: 'Full latency breakdown per state machine transition with cost tracking, token counters, and reproducible evaluation datasets.',
    tag: 'Telemetry',
  },
];

/** Render the features showcase section in cream background with biscuit cards. */
export function FeaturesSection(): React.ReactElement {
  return (
    <section id="features" className="bg-cream py-24 px-6 lg:px-12 border-b border-biscuit/60">
      <div className="max-w-content mx-auto flex flex-col gap-12">
        {/* Section Header */}
        <div className="text-center max-w-2xl mx-auto">
          <span className="text-xs font-sans font-semibold text-espresso uppercase tracking-wider px-3.5 py-1 rounded-full bg-oat/70 border border-biscuit mb-4 inline-block">
            Engineering Principles
          </span>
          <h2 className="font-serif text-4xl md:text-5xl font-normal text-espresso mb-4">
            Architected for <em className="italic text-latte">rigorous</em> enterprise reliability.
          </h2>
          <p className="font-sans text-base text-roast/90">
            Engineered with a locked stack so every teammate can inspect, test, and defend every line of code.
          </p>
        </div>

        {/* Feature Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {FEATURES.map((feature) => (
            <div
              key={feature.title}
              className="bg-cream border border-biscuit rounded-3xl p-7 shadow-warm hover:shadow-warm-lg transition-all duration-fast flex flex-col justify-between gap-6"
            >
              <div className="flex flex-col gap-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-mono uppercase font-semibold text-latte">
                    {feature.category}
                  </span>
                  <span className="text-[11px] font-sans font-medium px-2.5 py-0.5 rounded-full bg-oat text-espresso border border-biscuit/40">
                    {feature.tag}
                  </span>
                </div>
                <h3 className="font-serif text-2xl font-normal text-espresso leading-snug">
                  {feature.title}
                </h3>
                <p className="font-sans text-sm text-roast/90 leading-relaxed">
                  {feature.description}
                </p>
              </div>

              <div className="pt-4 border-t border-biscuit/40 flex items-center justify-between text-xs font-sans">
                <span className="text-latte font-medium">Verified by Pytest</span>
                <span className="text-espresso font-semibold">&rarr;</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

export default FeaturesSection;
