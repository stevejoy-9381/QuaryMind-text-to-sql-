import React, { useState } from 'react';

interface QueryPreset {
  id: string;
  title: string;
  prompt: string;
  sql: string;
  resultSummary: string;
  count: number;
}

const PRESETS: QueryPreset[] = [
  {
    id: 'branches',
    title: 'Regional Revenue',
    prompt: 'Compare order volumes and revenue across branches in Hyderabad and Bangalore',
    sql: `SELECT 
    b.name AS branch_name,
    b.city,
    COUNT(o.order_id) AS total_orders,
    ROUND(SUM(oi.qty * oi.unit_price_at_sale)::numeric, 2) AS gross_revenue
FROM branches b
JOIN orders o ON b.branch_id = o.branch_id
JOIN order_items oi ON o.order_id = oi.order_id
WHERE b.city IN ('Hyderabad', 'Bangalore')
GROUP BY b.name, b.city
ORDER BY gross_revenue DESC;`,
    resultSummary: 'Returned 6 branches in 48ms via qm_readonly connection role.',
    count: 6,
  },
  {
    id: 'margins',
    title: 'Product Margins',
    prompt: 'Which active product categories yield the highest gross margin?',
    sql: `SELECT 
    c.name AS category,
    COUNT(p.product_id) AS sku_count,
    ROUND(AVG(p.unit_price - p.cost_price)::numeric, 2) AS avg_unit_margin
FROM categories c
JOIN products p ON c.category_id = p.category_id
WHERE p.is_active = TRUE
GROUP BY c.name
ORDER BY avg_unit_margin DESC
LIMIT 5;`,
    resultSummary: 'Top category: Organic Gourmet (avg margin ₹420.00).',
    count: 5,
  },
  {
    id: 'returns',
    title: 'Customer Returns',
    prompt: 'Find top return reasons for online orders in the last quarter',
    sql: `SELECT 
    r.reason,
    COUNT(r.return_id) AS return_count,
    ROUND(SUM(r.refund_amt)::numeric, 2) AS total_refunded
FROM returns r
JOIN orders o ON r.order_id = o.order_id
WHERE o.channel IN ('app', 'web')
GROUP BY r.reason
ORDER BY return_count DESC;`,
    resultSummary: 'Most frequent reason: Damaged Packaging (34 returns).',
    count: 34,
  },
];

/** Render the interactive query demo section with 60% oat background and cream cards. */
export function DemoSection(): React.ReactElement {
  const [selectedId, setSelectedId] = useState<string>('branches');
  const [sliderLimit, setSliderLimit] = useState<number>(50);

  const activePreset = PRESETS.find((p) => p.id === selectedId) || PRESETS[0];

  return (
    <section id="demo" className="bg-oat/60 py-20 px-6 lg:px-12 border-b border-biscuit/60">
      <div className="max-w-content mx-auto flex flex-col gap-10">
        {/* Section Header */}
        <div className="text-center max-w-2xl mx-auto">
          <span className="text-xs font-sans font-semibold text-espresso uppercase tracking-wider px-3 py-1 rounded-full bg-biscuit/70 border border-biscuit mb-4 inline-block">
            Hands-on Sandbox
          </span>
          <h2 className="font-serif text-4xl md:text-5xl font-normal text-espresso mb-4">
            Try a query on <em className="italic text-caramel">Charminar Mart</em> live data.
          </h2>
          <p className="font-sans text-base text-roast/90">
            Select a retail query scenario below to see how QueryMind validates ASTs and guarantees safe read-only execution.
          </p>
        </div>

        {/* Selected / Unselected Query Presets */}
        <div className="flex flex-wrap items-center justify-center gap-3">
          {PRESETS.map((preset) => {
            const isSelected = preset.id === selectedId;
            return (
              <button
                key={preset.id}
                type="button"
                onClick={() => setSelectedId(preset.id)}
                className={`px-5 py-2.5 rounded-2xl text-sm font-sans font-medium transition-all duration-fast ${
                  isSelected
                    ? 'bg-espresso text-cream shadow-warm'
                    : 'bg-oat/50 border border-biscuit hover:border-latte text-espresso'
                }`}
              >
                {preset.title}
              </button>
            );
          })}
        </div>

        {/* Cream Card Container */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 bg-cream border border-biscuit rounded-3xl p-6 lg:p-8 shadow-warm">
          {/* Query & Controls */}
          <div className="lg:col-span-5 flex flex-col justify-between gap-6">
            <div className="flex flex-col gap-4">
              <span className="text-xs font-sans uppercase font-semibold text-latte tracking-wider">
                Natural Language Question
              </span>
              <p className="font-serif text-2xl text-espresso font-normal leading-snug">
                &ldquo;{activePreset.prompt}&rdquo;
              </p>

              {/* Slider control with biscuit track and latte labels */}
              <div className="flex flex-col gap-2 pt-4 border-t border-biscuit/40">
                <div className="flex items-center justify-between text-xs font-sans">
                  <span className="text-latte font-medium">Query Limit Ceiling:</span>
                  <span className="font-mono text-espresso font-bold">{sliderLimit} rows</span>
                </div>
                <input
                  type="range"
                  min="10"
                  max="100"
                  step="10"
                  value={sliderLimit}
                  onChange={(e) => setSliderLimit(Number(e.target.value))}
                  className="w-full h-2 rounded-lg bg-biscuit/60 accent-espresso cursor-pointer"
                />
                <span className="text-[11px] font-sans text-latte">
                  Safety AST parser automatically enforces this limit before execution.
                </span>
              </div>
            </div>

            {/* Status chip with caramel badge */}
            <div className="p-4 rounded-2xl bg-oat/60 border border-biscuit flex items-center justify-between">
              <span className="text-xs font-sans text-roast/90">Verified Records</span>
              <span className="bg-caramel text-cream font-mono font-bold text-xs rounded-full px-2.5 py-0.5">
                {activePreset.count} rows
              </span>
            </div>
          </div>

          {/* Generated SQL Code Viewer */}
          <div className="lg:col-span-7 flex flex-col rounded-2xl border border-biscuit bg-cream overflow-hidden shadow-warm">
            <div className="flex items-center justify-between px-4 py-3 bg-oat/40 border-b border-biscuit text-xs font-mono">
              <div className="flex items-center gap-2">
                <span className="w-2.5 h-2.5 rounded-full bg-caramel" />
                <span className="text-espresso font-semibold">retail_demo.orders</span>
              </div>
              <span className="text-latte">Read-Only Enforced</span>
            </div>
            <pre className="p-5 overflow-x-auto font-mono text-xs text-espresso leading-relaxed bg-cream flex-1">
              <code>{activePreset.sql}</code>
            </pre>
            <div className="px-5 py-3 border-t border-biscuit bg-oat/30 text-xs font-sans text-roast/90 flex items-center justify-between">
              <span>{activePreset.resultSummary}</span>
              <span className="font-mono text-latte">timeout: 5s</span>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

export default DemoSection;
