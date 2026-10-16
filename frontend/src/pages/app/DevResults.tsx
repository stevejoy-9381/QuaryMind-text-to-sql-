import React, { useState } from 'react';
import { useTheme } from '../../lib/theme';
import {
  AnswerCard,
  ResultTable,
  ResultChart,
  SqlPanel,
  StepsTrace,
  AssumptionsList,
  ActionBar,
  type AnswerResultData,
  type ChartSpec,
} from '../../components/result';

// Fixture Data 1: Category Sales (Bar Chart)
const FIXTURE_CATEGORY_DATA = [
  { category: 'Fresh Produce & Groceries', revenue: 4825000, order_count: 12450, margin_pct: 18.5 },
  { category: 'Apparel & Textiles', revenue: 3210000, order_count: 6820, margin_pct: 32.0 },
  { category: 'Packaged Foods & Beverages', revenue: 2450000, order_count: 9140, margin_pct: 21.4 },
  { category: 'Personal Care & Wellness', revenue: 1680000, order_count: 4520, margin_pct: 28.6 },
  { category: 'Home & Kitchen Essentials', revenue: 1125000, order_count: 2310, margin_pct: 24.2 },
];

// Fixture Data 2: Monthly Trend (Line Chart)
const FIXTURE_MONTHLY_DATA = [
  { month: 'Apr 2026', store_sales: 3200000, online_sales: 1400000 },
  { month: 'May 2026', store_sales: 3450000, online_sales: 1650000 },
  { month: 'Jun 2026', store_sales: 3100000, online_sales: 1800000 },
  { month: 'Jul 2026', store_sales: 3900000, online_sales: 2100000 },
  { month: 'Aug 2026', store_sales: 4250000, online_sales: 2450000 },
  { month: 'Sep 2026', store_sales: 4825000, online_sales: 2850000 },
];

// Fixture Data 3: Channel Share (Pie Chart)
const FIXTURE_CHANNEL_DATA = [
  { channel: 'Hyderabad Flagship Stores', volume: 5400000 },
  { channel: 'Bengaluru Express Outlets', volume: 3800000 },
  { channel: 'Chennai Central Stores', volume: 2900000 },
  { channel: 'Mobile App Direct Delivery', volume: 2100000 },
  { channel: 'Online Marketplace Partners', volume: 1200000 },
];

// Fixture Data 4: Scatter Plot (Order Value vs Item Count)
const FIXTURE_SCATTER_DATA = [
  { items: 2, order_value: 650 },
  { items: 4, order_value: 1420 },
  { items: 5, order_value: 1980 },
  { items: 8, order_value: 3450 },
  { items: 12, order_value: 5200 },
  { items: 15, order_value: 7800 },
  { items: 22, order_value: 11500 },
  { items: 30, order_value: 16400 },
];

const FIXTURE_SQL = `-- Monthly category revenue with margin calculations
SELECT
  c.name AS category,
  SUM(oi.quantity * oi.unit_price) AS revenue,
  COUNT(DISTINCT o.id) AS order_count,
  ROUND(AVG((p.retail_price - p.wholesale_price) / p.retail_price * 100), 1) AS margin_pct
FROM orders o
JOIN order_items oi ON o.id = oi.order_id
JOIN products p ON oi.product_id = p.id
JOIN categories c ON p.category_id = c.id
WHERE o.status != 'cancelled'
  AND o.created_at >= '2026-07-01'
GROUP BY c.name
ORDER BY revenue DESC
LIMIT 5;`;

const FIXTURE_EXPLANATION = `Fresh Produce & Groceries and Apparel generated the highest sales volume for Charminar Mart during Q3, contributing over ₹80.3 Lakhs in combined revenue.

1. Fresh Groceries accounted for 36% of overall retail transactions with a steady 18.5% margin.
2. Apparel achieved the highest category profit margin at 32.0% despite lower order volume.
3. Over 72% of high-margin items were purchased via store channel visits in Hyderabad and Bengaluru.`;

const FIXTURE_ANSWER_DATA: AnswerResultData = {
  explanation: FIXTURE_EXPLANATION,
  assumptions: [
    'Assumes calendar quarter Q3 (July to September 2026)',
    'Excludes cancelled and refunded transactions',
    'Amounts formatted in Indian Rupees (INR)',
  ],
  sql: FIXTURE_SQL,
  columns: ['category', 'revenue', 'order_count', 'margin_pct'],
  rows: FIXTURE_CATEGORY_DATA,
  totalRowCount: 312,
  isTruncated: true,
  chartSpec: {
    kind: 'bar',
    x: 'category',
    y: 'revenue',
    title: 'Q3 Category Revenue Distribution',
    xLabel: 'Category',
    yLabel: 'Revenue (INR)',
  },
  steps: [
    {
      step: 'ROUTE',
      message: 'Classified query as aggregated financial analytics for South India retail stores',
      durationMs: 38,
      durationFormatted: '38ms',
      status: 'completed',
    },
    {
      step: 'RETRIEVE',
      message: 'Retrieved semantic tables: orders, order_items, products, categories',
      durationMs: 82,
      durationFormatted: '82ms',
      status: 'completed',
    },
    {
      step: 'GENERATE',
      message: 'Drafted PostgreSQL query with join predicates on categories and items',
      durationMs: 240,
      durationFormatted: '240ms',
      status: 'completed',
    },
    {
      step: 'VALIDATE',
      message: 'AST parser verified read-only safety: no DROP, ALTER, or mutation operations',
      durationMs: 14,
      durationFormatted: '14ms',
      status: 'completed',
    },
    {
      step: 'REPAIR',
      message: 'Corrected alias reference for product wholesale margin calculation',
      durationMs: 110,
      durationFormatted: '110ms',
      repairNote: "Resolved ambiguous column 'wholesale_price' to qualified table reference 'p.wholesale_price'.",
      status: 'completed',
    },
    {
      step: 'EXECUTE',
      message: 'Executed query against Charminar Mart replica in 16.4ms; retrieved 5 summary rows',
      durationMs: 16,
      durationFormatted: '16ms',
      status: 'completed',
    },
    {
      step: 'EXPLAIN',
      message: 'Synthesized executive insights and calculated channel margin contributions',
      durationMs: 195,
      durationFormatted: '195ms',
      status: 'completed',
    },
  ],
  messageId: 'msg_fixture_dev_001',
  question: 'Top 5 performing product categories by revenue in South India (Q3)',
};

/**
 * Storybook-free demo route /app/dev/results:
 * Renders every result component with rich fixture data in both Light and Dark themes.
 */
export const DevResults: React.FC = () => {
  const { theme, toggleTheme } = useTheme();
  const [selectedChartType, setSelectedChartType] = useState<'bar' | 'line' | 'pie' | 'scatter'>('bar');

  const currentChartSpec: ChartSpec =
    selectedChartType === 'line'
      ? {
          kind: 'line',
          x: 'month',
          y: ['store_sales', 'online_sales'],
          title: 'Store vs Online Monthly Sales Trend',
          xLabel: 'Month',
          yLabel: 'Sales (₹)',
        }
      : selectedChartType === 'pie'
      ? {
          kind: 'pie',
          x: 'channel',
          y: 'volume',
          title: 'Regional Channel Sales Share',
        }
      : selectedChartType === 'scatter'
      ? {
          kind: 'scatter',
          x: 'items',
          y: 'order_value',
          title: 'Basket Size vs Order Value (INR)',
          xLabel: 'Items in Basket',
          yLabel: 'Order Value (₹)',
        }
      : {
          kind: 'bar',
          x: 'category',
          y: 'revenue',
          title: 'Q3 Category Revenue (INR)',
          xLabel: 'Category',
          yLabel: 'Revenue (₹)',
        };

  const currentChartData =
    selectedChartType === 'line'
      ? FIXTURE_MONTHLY_DATA
      : selectedChartType === 'pie'
      ? FIXTURE_CHANNEL_DATA
      : selectedChartType === 'scatter'
      ? FIXTURE_SCATTER_DATA
      : FIXTURE_CATEGORY_DATA;

  return (
    <div className="min-h-screen bg-oat text-moss-ink p-6 lg:p-12 space-y-12">
      {/* Top Banner & Theme Switcher */}
      <div className="max-w-content mx-auto flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 bg-paper border border-line rounded-2xl p-6 shadow-soft">
        <div>
          <span className="text-xs font-mono font-semibold uppercase tracking-wider text-lilac-deep">
            Design Verification Demo
          </span>
          <h1 className="font-serif text-3xl sm:text-4xl text-moss-ink mt-1">
            Result Components Gallery (/app/dev/results)
          </h1>
          <p className="text-sm font-sans text-moss-soft mt-1">
            Validating all 7 Result primitives with Indian Rupee formatting, series palette order, and theme toggle.
          </p>
        </div>

        {/* Direct Theme Toggle for testing both themes */}
        <div className="flex items-center gap-3 bg-oat/60 border border-line p-2 rounded-full">
          <span className="text-xs font-sans text-moss-soft px-2">Theme:</span>
          <button
            type="button"
            onClick={toggleTheme}
            className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-paper text-moss-ink border border-line font-medium text-xs shadow-xs hover:bg-oat transition-colors cursor-pointer"
          >
            <span>{theme === 'dark' ? '🌙 Dark Theme' : '☀️ Light Theme'}</span>
            <span className="text-[10px] text-moss-soft">(Click to switch)</span>
          </button>
        </div>
      </div>

      <div className="max-w-content mx-auto space-y-12">
        {/* SECTION 1: Integrated AnswerCard */}
        <section className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-heading text-2xl text-moss-ink">
              1. Integrated AnswerCard Container
            </h2>
            <span className="text-xs font-mono text-moss-soft bg-paper px-3 py-1 rounded-full border border-line">
              Prompt 28 Core Component
            </span>
          </div>
          <p className="text-sm text-moss-soft">
            Paper card featuring explanation text on top, assumptions list, tabbed views (Table, Chart, SQL, Steps), and ActionBar.
          </p>

          <AnswerCard data={FIXTURE_ANSWER_DATA} />
        </section>

        {/* SECTION 2: Standalone ResultTable */}
        <section className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-heading text-2xl text-moss-ink">
              2. ResultTable (Sticky Header & Rupee Formatting)
            </h2>
            <span className="text-xs font-mono text-moss-soft bg-paper px-3 py-1 rounded-full border border-line">
              ResultTable.tsx
            </span>
          </div>
          <p className="text-sm text-moss-soft">
            Sticky header, zebra rows in oat at 50%, right-aligned numbers in JetBrains Mono, rupee formatting with lakh/crore grouping, header sort, and copy as TSV.
          </p>

          <div className="bg-paper p-6 rounded-2xl border border-line shadow-soft">
            <ResultTable
              columns={['category', 'revenue', 'order_count', 'margin_pct']}
              rows={FIXTURE_CATEGORY_DATA}
              totalRowCount={312}
              isTruncated={true}
            />
          </div>
        </section>

        {/* SECTION 3: Standalone ResultChart (All 4 Types) */}
        <section className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-heading text-2xl text-moss-ink">
              3. ResultChart (Bar, Line, Pie, Scatter)
            </h2>
            <span className="text-xs font-mono text-moss-soft bg-paper px-3 py-1 rounded-full border border-line">
              ResultChart.tsx
            </span>
          </div>
          <p className="text-sm text-moss-soft">
            Series colours in order: lilac-deep, mint-deep, flare, butter-dark, rose-dark. Paper tooltip and table switcher toggle.
          </p>

          {/* Type Selector */}
          <div className="flex flex-wrap gap-2">
            {(['bar', 'line', 'pie', 'scatter'] as const).map((kind) => (
              <button
                key={kind}
                type="button"
                onClick={() => setSelectedChartType(kind)}
                className={`px-4 py-1.5 rounded-full text-xs font-medium uppercase font-mono tracking-wider border transition-all cursor-pointer ${
                  selectedChartType === kind
                    ? 'bg-moss-ink text-oat border-moss-ink shadow-xs'
                    : 'bg-paper text-moss-soft border-line hover:text-moss-ink'
                }`}
              >
                {kind} chart
              </button>
            ))}
          </div>

          <div className="bg-paper p-6 rounded-2xl border border-line shadow-soft">
            <ResultChart
              spec={currentChartSpec}
              data={currentChartData}
              totalRowCount={312}
            />
          </div>
        </section>

        {/* SECTION 4: Standalone SqlPanel */}
        <section className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-heading text-2xl text-moss-ink">
              4. SqlPanel (Palette Syntax Highlighting & Explain)
            </h2>
            <span className="text-xs font-mono text-moss-soft bg-paper px-3 py-1 rounded-full border border-line">
              SqlPanel.tsx
            </span>
          </div>
          <p className="text-sm text-moss-soft">
            Palette-only syntax colors, copy button, and 'Explain this SQL' interactive action.
          </p>

          <div className="bg-paper p-6 rounded-2xl border border-line shadow-soft">
            <SqlPanel
              sql={FIXTURE_SQL}
              initialExplanation={`1. Joins the orders table with order_items, products, and categories to aggregate retail revenue.\n2. Filters out cancelled purchases placed before the Q3 start date (2026-07-01).\n3. Computes the average retail-to-wholesale profit margin percentage for each category.\n4. Sorts output by total revenue descending and limits results to the top 5 performing departments.`}
            />
          </div>
        </section>

        {/* SECTION 5: Standalone StepsTrace */}
        <section className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-heading text-2xl text-moss-ink">
              5. StepsTrace (Timeline with Durations & Repair Note)
            </h2>
            <span className="text-xs font-mono text-moss-soft bg-paper px-3 py-1 rounded-full border border-line">
              StepsTrace.tsx
            </span>
          </div>
          <p className="text-sm text-moss-soft">
            Vertical timeline displaying step names, durations, and repair callouts.
          </p>

          <div className="bg-paper p-6 rounded-2xl border border-line shadow-soft">
            <StepsTrace steps={FIXTURE_ANSWER_DATA.steps} />
          </div>
        </section>

        {/* SECTION 6: Standalone AssumptionsList & ActionBar */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
          <section className="space-y-4">
            <h2 className="font-heading text-xl text-moss-ink">
              6. AssumptionsList
            </h2>
            <div className="bg-paper p-6 rounded-2xl border border-line shadow-soft space-y-3">
              <p className="text-xs text-moss-soft">Small butter pills for generator assumptions:</p>
              <AssumptionsList
                assumptions={[
                  'Assumes calendar quarter Q3',
                  'Excludes cancelled orders',
                  'Branch pricing converted to INR',
                ]}
              />
            </div>
          </section>

          <section className="space-y-4">
            <h2 className="font-heading text-xl text-moss-ink">
              7. ActionBar
            </h2>
            <div className="bg-paper p-6 rounded-2xl border border-line shadow-soft space-y-3">
              <p className="text-xs text-moss-soft">Action bar with Save, Export, Share, Re-run:</p>
              <ActionBar
                messageId="demo_msg_123"
                question="Top 5 products by revenue"
                onRerun={() => alert('Re-running query...')}
              />
            </div>
          </section>
        </div>
      </div>
    </div>
  );
};

export default DevResults;
