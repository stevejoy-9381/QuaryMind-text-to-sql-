import React from 'react';

export interface AssumptionsListProps {
  assumptions: string[];
  className?: string;
}

/**
 * AssumptionsList:
 * - Small butter pills for assumptions returned by the generator
 */
export const AssumptionsList: React.FC<AssumptionsListProps> = ({
  assumptions,
  className = '',
}) => {
  if (!assumptions || assumptions.length === 0) return null;

  return (
    <div className={`flex flex-wrap items-center gap-2 py-1 ${className}`}>
      <span className="text-[11px] font-sans font-medium uppercase tracking-wider text-moss-soft shrink-0">
        Assumptions:
      </span>
      {assumptions.map((item, idx) => (
        <span
          key={`assumption-${idx}`}
          className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-butter/40 dark:bg-butter/20 text-moss-ink border border-butter-dark/30 text-xs font-sans shadow-xs transition-colors hover:bg-butter/60"
        >
          <span className="w-1.5 h-1.5 rounded-full bg-butter-dark shrink-0" />
          <span>{item}</span>
        </span>
      ))}
    </div>
  );
};

export default AssumptionsList;
