import React, { useState } from 'react';
import {
  Button,
  Card,
  Pill,
  Badge,
  Input,
  Textarea,
  Select,
  Tabs,
  Modal,
  Toast,
  Skeleton,
  Tooltip,
  Avatar,
  EmptyState,
  CodeBlock,
  DataTable,
  ChartCard,
  Stepper,
  type StepItem,
} from '../components/ui';
import ThemeToggle from '../components/ThemeToggle';
import { useTheme } from '../lib/theme';

/** Render the complete Oat Studio design system showcase and component styleguide. */
export function Styleguide(): React.ReactElement {
  const { theme } = useTheme();

  // State for interactive components in the styleguide
  const [activeTab, setActiveTab] = useState('overview');
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [inputValue, setInputValue] = useState('SELECT count(*) FROM orders;');
  const [textareaValue, setTextareaValue] = useState(
    'Natural language query: What were the top revenue categories this month?'
  );
  const [selectValue, setSelectValue] = useState('postgres');

  // Agent steps demonstration data
  const agentSteps: StepItem[] = [
    {
      id: 'step-1',
      title: 'Intent & Entity Extraction',
      description: 'Identified tables: orders, customers. Identified metrics: sum(total_amount).',
      status: 'completed',
    },
    {
      id: 'step-2',
      title: 'SQL Generation & Safety Validation',
      description: 'Validated read-only AST with sqlglot. Enforced LIMIT 100.',
      status: 'completed',
    },
    {
      id: 'step-3',
      title: 'Agent State Machine: Query Execution',
      description: 'Executing against retail_demo read-only connection...',
      status: 'active',
    },
    {
      id: 'step-4',
      title: 'Result Synthesis & Visual Generation',
      description: 'Pending execution completion.',
      status: 'pending',
    },
  ];

  // Table sample data
  const sampleTableData = [
    { id: '1', category: 'Apparel', sales: '$48,290.00', count: 1240, status: 'Active' },
    { id: '2', category: 'Electronics', sales: '$112,450.50', count: 830, status: 'Active' },
    { id: '3', category: 'Home Goods', sales: '$23,120.00', count: 410, status: 'Review' },
  ];

  const sampleColumns = [
    { key: 'category', header: 'Category' },
    { key: 'sales', header: 'Revenue', isNumeric: true },
    { key: 'count', header: 'Orders', isNumeric: true },
    {
      key: 'status',
      header: 'Status',
      render: (row: { status: string }) => (
        <Badge variant={row.status === 'Active' ? 'success' : 'warning'} dot>
          {row.status}
        </Badge>
      ),
    },
  ];

  // WHY: Color swatches document exact hex and semantic role for developer reference
  const paletteSwatches = [
    { name: 'oat', hex: '#F4EEE2', desc: 'Page background', bgClass: 'bg-oat', border: true },
    { name: 'paper', hex: '#FFFAF0', desc: 'Cards and panels', bgClass: 'bg-paper', border: true },
    { name: 'moss-ink', hex: '#1D2A23', desc: 'Primary text / ink', bgClass: 'bg-moss-ink', lightText: true },
    { name: 'moss-soft', hex: '#5B6B61', desc: 'Secondary text', bgClass: 'bg-moss-soft', lightText: true },
    { name: 'line', hex: '#E2D9C6', desc: 'Borders & dividers', bgClass: 'bg-line', border: true },
    { name: 'lilac', hex: '#D8CBF4', desc: 'AI and agent block', bgClass: 'bg-lilac' },
    { name: 'lilac-deep', hex: '#6C4FD1', desc: 'Links & focus ring', bgClass: 'bg-lilac-deep', lightText: true },
    { name: 'peach', hex: '#FFCFB3', desc: 'History and saved block', bgClass: 'bg-peach' },
    { name: 'mint', hex: '#C8EBD6', desc: 'Data and success block', bgClass: 'bg-mint' },
    { name: 'mint-deep', hex: '#2E7D57', desc: 'Success deep accent', bgClass: 'bg-mint-deep', lightText: true },
    { name: 'butter', hex: '#FBE59B', desc: 'Evals & metrics block', bgClass: 'bg-butter' },
    { name: 'rose', hex: '#F6C6D3', desc: 'Security & roles block', bgClass: 'bg-rose' },
    { name: 'flare', hex: '#FF5A36', desc: 'The ONE sharp CTA accent', bgClass: 'bg-flare', lightText: true },
    { name: 'warning', hex: '#B7791F', desc: 'Warning alert state', bgClass: 'bg-warning', lightText: true },
    { name: 'danger', hex: '#C03A28', desc: 'Danger alert state', bgClass: 'bg-danger', lightText: true },
  ];

  const darkSwatches = [
    { name: 'night', hex: '#111815', desc: 'Night background', bgClass: 'bg-night', lightText: true },
    { name: 'night-card', hex: '#1A2420', desc: 'Night card surface', bgClass: 'bg-night-card', lightText: true },
    { name: 'night-line', hex: '#2B3832', desc: 'Night border divider', bgClass: 'bg-night-line', lightText: true },
    { name: 'night-text', hex: '#F1ECDF', desc: 'Night primary text', bgClass: 'bg-night-text', border: true },
    { name: 'night-soft', hex: '#A3B0A8', desc: 'Night secondary text', bgClass: 'bg-night-soft', lightText: true },
  ];

  return (
    <div className="min-h-screen bg-oat text-moss-ink transition-colors duration-fast p-6 md:p-12">
      <div className="max-w-content mx-auto flex flex-col gap-12">
        {/* Header Bar */}
        <header className="flex flex-col md:flex-row items-start md:items-center justify-between gap-4 pb-6 border-b border-line">
          <div>
            <div className="flex items-center gap-3">
              <h1 className="font-heading text-4xl font-normal tracking-tight">
                QueryMind Design System
              </h1>
              <Badge variant="info">Oat Studio</Badge>
            </div>
            <p className="font-sans text-sm text-moss-soft mt-1">
              Deterministic Tailwind tokens, Oat Studio palette, and component kit. Current theme:{' '}
              <span className="font-mono font-semibold">{theme}</span>
            </p>
          </div>
          <ThemeToggle />
        </header>

        {/* Contrast Verification Section */}
        <section className="flex flex-col gap-4">
          <div className="flex items-center justify-between">
            <h2 className="font-heading text-2xl font-normal">WCAG Contrast Ratios (Minimum 4.5:1)</h2>
            <Badge variant="success" dot>All Verified &gt; 4.5:1</Badge>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <Card className="flex flex-col gap-1">
              <span className="text-xs font-mono text-moss-soft">Light Body Text</span>
              <span className="font-heading text-3xl">12.91 : 1</span>
              <span className="text-xs text-moss-soft">moss-ink (#1D2A23) on oat (#F4EEE2)</span>
            </Card>
            <Card className="flex flex-col gap-1">
              <span className="text-xs font-mono text-moss-soft">Light Muted Text</span>
              <span className="font-heading text-3xl">4.88 : 1</span>
              <span className="text-xs text-moss-soft">moss-soft (#5B6B61) on oat (#F4EEE2)</span>
            </Card>
            <Card className="flex flex-col gap-1">
              <span className="text-xs font-mono text-moss-soft">Dark Body Text</span>
              <span className="font-heading text-3xl">15.28 : 1</span>
              <span className="text-xs text-moss-soft">night-text (#F1ECDF) on night (#111815)</span>
            </Card>
            <Card className="flex flex-col gap-1">
              <span className="text-xs font-mono text-moss-soft">Dark Muted Text</span>
              <span className="font-heading text-3xl">8.01 : 1</span>
              <span className="text-xs text-moss-soft">night-soft (#A3B0A8) on night (#111815)</span>
            </Card>
          </div>
        </section>

        {/* Color Palette Grid */}
        <section className="flex flex-col gap-6">
          <h2 className="font-heading text-2xl font-normal">Locked Color Palette</h2>
          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-5 gap-4">
            {paletteSwatches.map((swatch) => (
              <Card key={swatch.name} className="p-3 flex flex-col gap-2">
                <div
                  className={`w-full h-14 rounded-input ${swatch.bgClass} ${
                    swatch.border ? 'border border-line' : ''
                  }`}
                />
                <div>
                  <div className="flex items-center justify-between text-xs font-mono font-medium">
                    <span>{swatch.name}</span>
                    <span className="text-moss-soft">{swatch.hex}</span>
                  </div>
                  <p className="text-xs font-sans text-moss-soft mt-0.5">{swatch.desc}</p>
                </div>
              </Card>
            ))}
          </div>

          <h3 className="font-heading text-xl font-normal mt-2">Dark Theme Tokens (Night)</h3>
          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-5 gap-4">
            {darkSwatches.map((swatch) => (
              <Card key={swatch.name} className="p-3 flex flex-col gap-2">
                <div
                  className={`w-full h-14 rounded-input ${swatch.bgClass} ${
                    swatch.border ? 'border border-line' : ''
                  }`}
                />
                <div>
                  <div className="flex items-center justify-between text-xs font-mono font-medium">
                    <span>{swatch.name}</span>
                    <span className="text-moss-soft">{swatch.hex}</span>
                  </div>
                  <p className="text-xs font-sans text-moss-soft mt-0.5">{swatch.desc}</p>
                </div>
              </Card>
            ))}
          </div>
        </section>

        {/* Typography Showcase */}
        <section className="flex flex-col gap-4">
          <h2 className="font-heading text-2xl font-normal">Typography Scale &amp; Fonts</h2>
          <Card className="flex flex-col gap-6">
            <div className="flex flex-col gap-2">
              <span className="text-xs font-mono text-moss-soft">Display &amp; Headings — Instrument Serif</span>
              <h1 className="font-heading text-5xl">72px The Curious Mind Asks Better Questions</h1>
              <h2 className="font-heading text-4xl">56px Intelligent SQL Generation with Guardrails</h2>
              <h3 className="font-heading text-3xl">40px Safe Database Exploration for Everyone</h3>
              <h4 className="font-heading text-2xl">28px Agent State Machine &amp; Execution Stream</h4>
              <h5 className="font-heading text-xl">22px Metric Trends &amp; Precision Evaluation</h5>
            </div>
            <div className="pt-4 border-t border-line flex flex-col gap-2">
              <span className="text-xs font-mono text-moss-soft">UI &amp; Body — DM Sans (16px base / 1.55 line height)</span>
              <p className="font-sans text-base text-moss-ink">
                QueryMind is designed with the Oat Studio palette. Natural paper warmth replaces harsh white backgrounds,
                and moss-ink typography delivers clarity without pure black.
              </p>
              <p className="font-sans text-sm text-moss-soft">
                Secondary captions, metadata labels, and helper descriptions maintain high contrast while establishing subtle visual hierarchy.
              </p>
            </div>
            <div className="pt-4 border-t border-line flex flex-col gap-2">
              <span className="text-xs font-mono text-moss-soft">SQL &amp; Code — JetBrains Mono</span>
              <p className="font-mono text-xs text-moss-ink">
                SELECT order_id, sum(amount) FROM retail_demo.orders GROUP BY 1 LIMIT 50;
              </p>
            </div>
          </Card>
        </section>

        {/* Buttons Section */}
        <section className="flex flex-col gap-4">
          <h2 className="font-heading text-2xl font-normal">Buttons &amp; Actions</h2>
          <Card className="flex flex-col gap-6">
            <div>
              <span className="text-xs font-mono text-moss-soft block mb-3">Variants</span>
              <div className="flex flex-wrap items-center gap-3">
                <Button variant="flare">Flare CTA (Single Main)</Button>
                <Button variant="ink">Ink Primary</Button>
                <Button variant="soft">Soft Outline</Button>
                <Button variant="ghost">Ghost Action</Button>
                <Button variant="ink" disabled>Disabled State</Button>
              </div>
            </div>
            <div className="pt-4 border-t border-line">
              <span className="text-xs font-mono text-moss-soft block mb-3">Sizes</span>
              <div className="flex flex-wrap items-center gap-3">
                <Button size="sm" variant="ink">Small (sm)</Button>
                <Button size="md" variant="ink">Medium (md)</Button>
                <Button size="lg" variant="ink">Large (lg)</Button>
              </div>
            </div>
          </Card>
        </section>

        {/* Pills and Badges */}
        <section className="flex flex-col gap-4">
          <h2 className="font-heading text-2xl font-normal">Pills, Badges &amp; Avatars</h2>
          <Card className="flex flex-col gap-6">
            <div>
              <span className="text-xs font-mono text-moss-soft block mb-3">
                Semantic Meaning Pills (999px radius)
              </span>
              <div className="flex flex-wrap items-center gap-3">
                <Pill variant="lilac">Lilac — AI &amp; Agent</Pill>
                <Pill variant="mint">Mint — Data &amp; Success</Pill>
                <Pill variant="peach">Peach — History &amp; Saved</Pill>
                <Pill variant="butter">Butter — Evals &amp; Metrics</Pill>
                <Pill variant="rose">Rose — Security &amp; Roles</Pill>
                <Pill variant="default">Default Paper</Pill>
              </div>
            </div>
            <div className="pt-4 border-t border-line">
              <span className="text-xs font-mono text-moss-soft block mb-3">Status Badges</span>
              <div className="flex flex-wrap items-center gap-3">
                <Badge variant="success" dot>Completed</Badge>
                <Badge variant="warning" dot>Validating</Badge>
                <Badge variant="danger" dot>Access Denied</Badge>
                <Badge variant="info" dot>Streaming</Badge>
                <Badge variant="neutral">Read Only</Badge>
              </div>
            </div>
            <div className="pt-4 border-t border-line">
              <span className="text-xs font-mono text-moss-soft block mb-3">Avatars &amp; Tooltips</span>
              <div className="flex flex-wrap items-center gap-4">
                <Tooltip content="Agent Orchestrator" position="top">
                  <Avatar name="Agent Orchestrator" size="sm" />
                </Tooltip>
                <Tooltip content="Steve Joy (User)" position="top">
                  <Avatar name="Steve Joy" size="md" />
                </Tooltip>
                <Tooltip content="QueryMind System" position="bottom">
                  <Avatar name="QueryMind Admin" size="lg" />
                </Tooltip>
              </div>
            </div>
          </Card>
        </section>

        {/* Form Controls */}
        <section className="flex flex-col gap-4">
          <h2 className="font-heading text-2xl font-normal">Form Controls (14px Radius)</h2>
          <Card className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <Input
              label="SQL Input Field"
              value={inputValue}
              onChange={(e) => setInputValue(e.target.value)}
              helperText="Focus ring uses lilac-deep token"
            />
            <Select
              label="Target Database"
              value={selectValue}
              onChange={(e) => setSelectValue(e.target.value)}
              options={[
                { value: 'postgres', label: 'retail_demo (Read-Only)' },
                { value: 'querymind_app', label: 'querymind_app (Application)' },
              ]}
              helperText="Enforced read-only connection role"
            />
            <Input
              label="Error State Input"
              value="DROP TABLE users;"
              error="Destructive DDL is rejected by QueryMind AST validator"
            />
            <div className="md:col-span-3">
              <Textarea
                label="Natural Language Query Input"
                value={textareaValue}
                onChange={(e) => setTextareaValue(e.target.value)}
                helperText="Multi-line natural query input with 14px radius"
              />
            </div>
          </Card>
        </section>

        {/* Navigation & Tabs */}
        <section className="flex flex-col gap-4">
          <h2 className="font-heading text-2xl font-normal">Tabs &amp; Segmented Controls</h2>
          <Card className="flex flex-col gap-4">
            <Tabs
              activeId={activeTab}
              onChange={setActiveTab}
              items={[
                { id: 'overview', label: 'Query Overview', badge: '3' },
                { id: 'sql', label: 'Generated SQL' },
                { id: 'evals', label: 'Evaluations', badge: '98%' },
                { id: 'logs', label: 'Observability' },
              ]}
            />
            <div className="p-4 rounded-input bg-oat text-xs font-mono text-moss-soft">
              Active Tab Key: <span className="text-moss-ink font-semibold">{activeTab}</span>
            </div>
          </Card>
        </section>

        {/* Feedback: Toasts & Skeletons */}
        <section className="flex flex-col gap-4">
          <h2 className="font-heading text-2xl font-normal">Feedback, Toasts &amp; Skeletons</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Toast
              type="success"
              title="Query Executed in 142ms"
              message="Fetched 124 records from retail_demo.orders."
            />
            <Toast
              type="info"
              title="Semantic Cache Hit"
              message="Retrieved pre-computed embedding from FAISS index."
            />
            <Toast
              type="warning"
              title="Execution Notice"
              message="Enforced mandatory query limit to prevent memory overflow."
            />
            <Toast
              type="danger"
              title="Security Constraint"
              message="User does not have access permissions for table payroll."
            />
          </div>
          <Card className="flex flex-col gap-3">
            <span className="text-xs font-mono text-moss-soft">Skeleton Loading Placeholders</span>
            <Skeleton variant="text" className="w-1/3" />
            <Skeleton variant="rect" className="w-full h-12" />
            <div className="flex items-center gap-3">
              <Skeleton variant="circle" className="w-10 h-10" />
              <div className="flex-1 flex flex-col gap-1">
                <Skeleton variant="text" className="w-1/2" />
                <Skeleton variant="text" className="w-1/4" />
              </div>
            </div>
          </Card>
        </section>

        {/* CodeBlock & DataTable */}
        <section className="flex flex-col gap-4">
          <h2 className="font-heading text-2xl font-normal">CodeBlock &amp; DataTable</h2>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <CodeBlock
              title="Generated Safe SQL"
              language="sql"
              code={`-- QueryMind Generated SQL (Verified Read-Only)
SELECT 
    c.category_name,
    COUNT(o.order_id) AS total_orders,
    ROUND(SUM(o.total_amount)::numeric, 2) AS total_revenue
FROM retail_demo.orders o
JOIN retail_demo.categories c ON o.category_id = c.id
WHERE o.created_at >= '2026-01-01'
GROUP BY c.category_name
ORDER BY total_revenue DESC
LIMIT 50;`}
            />

            <DataTable
              keyField="id"
              columns={sampleColumns}
              data={sampleTableData}
            />
          </div>
        </section>

        {/* Analytics Card & Agent Stepper */}
        <section className="flex flex-col gap-4">
          <h2 className="font-heading text-2xl font-normal">Analytics Card &amp; Agent Stepper</h2>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <ChartCard
              title="Monthly Revenue Trend"
              subtitle="Aggregated from retail_demo orders"
              metric="$184,160.50"
              trend={{ label: '+12.4% vs last period', variant: 'success' }}
            >
              <div className="w-full h-full flex flex-col justify-end gap-2 p-2 bg-oat/50 rounded-input border border-line">
                <div className="flex items-end justify-between h-32 px-4 gap-3">
                  <div className="flex-1 bg-mint/80 rounded-sm h-[40%]" title="Jan: $72k" />
                  <div className="flex-1 bg-mint/80 rounded-sm h-[60%]" title="Feb: $110k" />
                  <div className="flex-1 bg-mint/80 rounded-sm h-[50%]" title="Mar: $90k" />
                  <div className="flex-1 bg-mint/80 rounded-sm h-[85%]" title="Apr: $155k" />
                  <div className="flex-1 bg-flare rounded-sm h-[100%]" title="May (Peak): $184k" />
                </div>
                <div className="flex justify-between text-[10px] font-mono text-moss-soft px-4">
                  <span>Jan</span>
                  <span>Feb</span>
                  <span>Mar</span>
                  <span>Apr</span>
                  <span className="text-flare font-bold">May</span>
                </div>
              </div>
            </ChartCard>

            <Card lift>
              <div className="flex items-center justify-between pb-3 border-b border-line mb-4">
                <h3 className="font-heading text-xl font-normal text-moss-ink">Agent Execution Stepper</h3>
                <Badge variant="info">In Flight</Badge>
              </div>
              <Stepper steps={agentSteps} />
            </Card>
          </div>
        </section>

        {/* Empty State & Modal Dialog */}
        <section className="flex flex-col gap-4">
          <h2 className="font-heading text-2xl font-normal">EmptyState &amp; Modal Dialog</h2>
          <EmptyState
            title="No Queries Saved Yet"
            description="Explore your PostgreSQL database with natural language. Star your favorite queries to pin them here."
            action={
              <Button variant="flare" onClick={() => setIsModalOpen(true)}>
                Open Modal Demonstration
              </Button>
            }
          />

          <Modal
            isOpen={isModalOpen}
            onClose={() => setIsModalOpen(false)}
            title="Confirm Query Execution"
            description="QueryMind will run this read-only query against the retail_demo database."
            footer={
              <>
                <Button variant="soft" onClick={() => setIsModalOpen(false)}>
                  Cancel
                </Button>
                <Button variant="flare" onClick={() => setIsModalOpen(false)}>
                  Execute Query
                </Button>
              </>
            }
          >
            <p className="text-sm font-sans text-moss-ink">
              The query has passed AST verification via sqlglot. No data will be modified.
            </p>
          </Modal>
        </section>

        {/* Footer */}
        <footer className="pt-8 border-t border-line text-center text-xs font-mono text-moss-soft">
          QueryMind Design System • Oat Studio • Prompt 2
        </footer>
      </div>
    </div>
  );
}

export default Styleguide;
