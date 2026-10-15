import React from 'react';

export interface SkeletonProps extends React.HTMLAttributes<HTMLDivElement> {
  variant?: 'text' | 'rect' | 'circle';
}

/** Render a loading skeleton placeholder using line and oat surfaces with subtle pulse. */
export function Skeleton({
  variant = 'rect',
  className = '',
  ...props
}: SkeletonProps): React.ReactElement {
  // WHY: Rounded styling aligns with standard radii: circles for avatars, inputs for blocks
  const radius =
    variant === 'circle'
      ? 'rounded-pill'
      : variant === 'text'
      ? 'rounded-sm h-4 my-1'
      : 'rounded-input';

  return (
    <div
      aria-hidden="true"
      className={`animate-pulse bg-line/50 ${radius} ${className}`}
      {...props}
    />
  );
}

export default Skeleton;
