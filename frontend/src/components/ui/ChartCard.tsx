import React from 'react';
import Card from './Card';
import Badge, { type BadgeVariant } from './Badge';

export interface ChartCardProps {
  title: string;
  subtitle?: string;
  metric?: string | number;
  trend?: {
    label: string;
    variant: BadgeVariant;
  };
  children: React.ReactNode;
  className?: string;
}

/** Render an analytics chart container with metric callouts and Oat Studio card framing. */
export function ChartCard({
  title,
  subtitle,
  metric,
  trend,
  children,
  className = '',
}: ChartCardProps): React.ReactElement {
  // WHY: Metric cards combine Instrument Serif headings with monospace metric numbers
  return (
    <Card lift className={`flex flex-col gap-4 ${className}`}>
      <div className="flex items-start justify-between">
        <div>
          <h3 className="font-heading text-xl font-normal text-moss-ink">{title}</h3>
          {subtitle && <p className="text-xs font-sans text-moss-soft mt-0.5">{subtitle}</p>}
        </div>
        {trend && <Badge variant={trend.variant} dot>{trend.label}</Badge>}
      </div>

      {metric !== undefined && (
        <div className="text-3xl font-heading text-moss-ink">
          {metric}
        </div>
      )}

      <div className="w-full h-48 flex items-center justify-center">
        {children}
      </div>
    </Card>
  );
}

export default ChartCard;
