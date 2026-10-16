import React, { useState } from 'react';
import type { AnswerResultData } from './types';
import { ResultTable } from './ResultTable';
import { ResultChart } from './ResultChart';
import { SqlPanel } from './SqlPanel';
import { StepsTrace } from './StepsTrace';
import { AssumptionsList } from './AssumptionsList';
import { ActionBar } from './ActionBar';
import { Tabs, type TabItem } from '../ui/Tabs';

export interface AnswerCardProps {
  data: AnswerResultData;
  onSave?: () => void;
  onExportCsv?: () => void;
  onShare?: (url: string) => void;
  onRerun?: () => void;
  className?: string;
}

const RESULT_TABS: TabItem[] = [
  { id: 'table', label: 'Table' },
  { id: 'chart', label: 'Chart' },
  { id: 'sql', label: 'SQL' },
  { id: 'steps', label: 'Steps' },
];

/**
 * AnswerCard (Result Container):
 * - Paper card with explanation text on top
 * - Optional assumptions pill list
 * - Tabs: Table, Chart, SQL, Steps
 * - ActionBar for Save, Export, Share, and Re-run
 */
export const AnswerCard: React.FC<AnswerCardProps> = ({
  data,
  onSave,
  onExportCsv,
  onShare,
  onRerun,
  className = '',
}) => {
  // If chartSpec is available, default to Chart or Table
  const defaultTab = data.chartSpec ? 'chart' : 'table';
  const [activeTab, setActiveTab] = useState<string>(defaultTab);

  // Tab badges
  const tabsWithBadges: TabItem[] = RESULT_TABS.map((tab) => {
    if (tab.id === 'table') {
      return { ...tab, badge: data.rows.length };
    }
    if (tab.id === 'steps') {
      return { ...tab, badge: data.steps.length };
    }
    return tab;
  });

  return (
    <div
      className={`bg-paper border border-line rounded-2xl p-6 shadow-soft text-moss-ink flex flex-col gap-5 transition-all ${className}`}
    >
      {/* 1. Explanation text ON TOP */}
      {data.explanation && (
        <div className="space-y-2">
          <span className="text-[11px] font-sans font-semibold uppercase tracking-wider text-moss-soft">
            Executive Summary
          </span>
          <div className="text-sm sm:text-base font-sans text-moss-ink leading-relaxed whitespace-pre-line">
            {data.explanation}
          </div>
        </div>
      )}

      {/* Assumptions List if available */}
      {data.assumptions && data.assumptions.length > 0 && (
        <AssumptionsList assumptions={data.assumptions} />
      )}

      {/* 2. Segmented Tabs: Table, Chart, SQL, Steps */}
      <div className="border-t border-line/60 pt-4">
        <div className="flex items-center justify-between mb-4">
          <Tabs
            items={tabsWithBadges}
            activeId={activeTab}
            onChange={setActiveTab}
          />
        </div>

        {/* Tab Content Display */}
        <div className="w-full">
          {activeTab === 'table' && (
            <ResultTable
              columns={data.columns}
              rows={data.rows}
              totalRowCount={data.totalRowCount}
              isTruncated={data.isTruncated}
            />
          )}

          {activeTab === 'chart' && (
            data.chartSpec ? (
              <ResultChart
                spec={data.chartSpec}
                data={data.rows}
                columns={data.columns}
                totalRowCount={data.totalRowCount}
                isTruncated={data.isTruncated}
              />
            ) : (
              <div className="p-8 text-center text-xs text-moss-soft bg-oat/30 rounded-2xl border border-line">
                No visual chart specification recommended for this tabular dataset.
              </div>
            )
          )}

          {activeTab === 'sql' && (
            <SqlPanel
              sql={data.sql}
            />
          )}

          {activeTab === 'steps' && (
            <StepsTrace
              steps={data.steps}
            />
          )}
        </div>
      </div>

      {/* 3. Bottom Action Bar: Save, Export, Share, Re-run */}
      <ActionBar
        messageId={data.messageId}
        question={data.question}
        onSave={onSave}
        onExportCsv={onExportCsv}
        onShare={onShare}
        onRerun={onRerun}
      />
    </div>
  );
};

export default AnswerCard;
