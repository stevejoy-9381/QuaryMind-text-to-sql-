import React from 'react';
import { Skeleton } from '../ui/Skeleton';

/**
 * Skeleton loading placeholder for tabular data structures.
 */
export function TableSkeleton({ rows = 5, cols = 4 }: { rows?: number; cols?: number }): React.ReactElement {
  return (
    <div
      role="status"
      aria-label="Loading table data"
      className="w-full rounded-card border border-line bg-paper overflow-hidden shadow-soft"
    >
      {/* Header Skeleton */}
      <div className="bg-oat border-b border-line px-4 py-3 flex gap-4">
        {Array.from({ length: cols }).map((_, i) => (
          <Skeleton key={i} variant="rect" className="h-4 flex-1 bg-line/60" />
        ))}
      </div>
      {/* Rows Skeleton */}
      <div className="divide-y divide-line">
        {Array.from({ length: rows }).map((_, r) => (
          <div key={r} className="px-4 py-3 flex gap-4 items-center">
            {Array.from({ length: cols }).map((_, c) => (
              <Skeleton
                key={c}
                variant="rect"
                className={`h-4 bg-line/40 ${c === 0 ? 'flex-[1.5]' : 'flex-1'}`}
              />
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}

/**
 * Skeleton loading placeholder for visual charts and data graphs.
 */
export function ChartSkeleton({ height = 240 }: { height?: number }): React.ReactElement {
  return (
    <div
      role="status"
      aria-label="Loading chart"
      className="p-5 rounded-card bg-paper border border-line shadow-soft space-y-4"
    >
      <div className="flex justify-between items-center">
        <Skeleton variant="rect" className="h-5 w-40 bg-line/60" />
        <Skeleton variant="rect" className="h-4 w-24 bg-line/40" />
      </div>

      <div
        style={{ height }}
        className="flex items-end justify-between gap-3 pt-6 border-b border-l border-line px-3"
      >
        <Skeleton variant="rect" className="w-12 h-1/3 bg-line/40 rounded-t-input" />
        <Skeleton variant="rect" className="w-12 h-2/3 bg-line/50 rounded-t-input" />
        <Skeleton variant="rect" className="w-12 h-1/2 bg-line/40 rounded-t-input" />
        <Skeleton variant="rect" className="w-12 h-4/5 bg-line/60 rounded-t-input" />
        <Skeleton variant="rect" className="w-12 h-3/5 bg-line/50 rounded-t-input" />
        <Skeleton variant="rect" className="w-12 h-1/4 bg-line/40 rounded-t-input" />
      </div>

      <div className="flex justify-between text-xs text-moss-soft pt-1">
        <Skeleton variant="rect" className="h-3 w-16 bg-line/40" />
        <Skeleton variant="rect" className="h-3 w-16 bg-line/40" />
        <Skeleton variant="rect" className="h-3 w-16 bg-line/40" />
      </div>
    </div>
  );
}

/**
 * Skeleton loading placeholder for conversation query history lists.
 */
export function HistoryListSkeleton({ items = 4 }: { items?: number }): React.ReactElement {
  return (
    <div
      role="status"
      aria-label="Loading history list"
      className="space-y-3"
    >
      {Array.from({ length: items }).map((_, i) => (
        <div
          key={i}
          className="p-4 rounded-card bg-paper border border-line shadow-soft flex items-start justify-between gap-4"
        >
          <div className="space-y-2 flex-1">
            <Skeleton variant="rect" className="h-4 w-3/4 bg-line/60" />
            <Skeleton variant="rect" className="h-3 w-1/3 bg-line/40" />
          </div>
          <Skeleton variant="circle" className="w-8 h-8 bg-line/40 flex-shrink-0" />
        </div>
      ))}
    </div>
  );
}

/**
 * Skeleton loading placeholder for KPI and summary stat cards.
 */
export function CardSkeleton({ count = 4 }: { count?: number }): React.ReactElement {
  return (
    <div
      role="status"
      aria-label="Loading metrics"
      className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4"
    >
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className="p-5 rounded-card bg-paper border border-line shadow-soft space-y-3">
          <Skeleton variant="rect" className="h-3 w-28 bg-line/40" />
          <Skeleton variant="rect" className="h-8 w-20 bg-line/60" />
          <Skeleton variant="rect" className="h-3 w-36 bg-line/30" />
        </div>
      ))}
    </div>
  );
}
