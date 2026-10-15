import React from 'react';
import Card from './Card';

export interface EmptyStateProps {
  title: string;
  description: string;
  icon?: string;
  action?: React.ReactNode;
  className?: string;
}

/** Render a vacant state prompt with Instrument Serif headline and optional call to action. */
export function EmptyState({
  title,
  description,
  icon = '✦',
  action,
  className = '',
}: EmptyStateProps): React.ReactElement {
  // WHY: Empty states use an oat backdrop badge and Instrument Serif heading to maintain brand warmth
  return (
    <Card className={`text-center py-12 px-6 flex flex-col items-center justify-center ${className}`}>
      <div className="w-12 h-12 rounded-pill bg-oat border border-line text-moss-soft text-xl flex items-center justify-center mb-4">
        {icon}
      </div>
      <h3 className="font-heading text-2xl font-normal text-moss-ink mb-2">
        {title}
      </h3>
      <p className="font-sans text-sm text-moss-soft max-w-md mx-auto mb-6">
        {description}
      </p>
      {action && <div>{action}</div>}
    </Card>
  );
}

export default EmptyState;
