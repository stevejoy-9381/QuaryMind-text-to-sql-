import React from 'react';

export interface CardProps extends React.HTMLAttributes<HTMLDivElement> {
  lift?: boolean;
}

/** Render a panel or container using 24px card radius, paper surface, and warm shadow. */
export function Card({
  lift = false,
  className = '',
  children,
  ...props
}: CardProps): React.ReactElement {
  // WHY: Cards use 24px rounded corners and 180ms 2px lift per design specification
  const liftClass = lift ? 'card-lift' : '';
  return (
    <div
      className={`bg-paper border border-line rounded-card p-6 shadow-soft text-moss-ink ${liftClass} ${className}`}
      {...props}
    >
      {children}
    </div>
  );
}

export default Card;
