import React from 'react';

export type PillVariant = 'lilac' | 'mint' | 'peach' | 'butter' | 'rose' | 'default';

export interface PillProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: PillVariant;
}

const variantStyles: Record<PillVariant, string> = {
  // WHY: Each pastel color communicates a domain meaning (lilac=agent, mint=data, peach=history, butter=evals, rose=security)
  lilac: 'bg-lilac text-lilac-deep border-line',
  mint: 'bg-mint text-mint-deep border-line',
  peach: 'bg-peach text-moss-ink border-line',
  butter: 'bg-butter text-warning border-line',
  rose: 'bg-rose text-danger border-line',
  default: 'bg-paper text-moss-ink border-line',
};

/** Render a compact pill with 999px radius and domain-specific pastel styling. */
export function Pill({
  variant = 'default',
  className = '',
  children,
  ...props
}: PillProps): React.ReactElement {
  return (
    <span
      className={`inline-flex items-center px-3 py-1 rounded-pill text-xs font-sans font-medium border ${variantStyles[variant]} ${className}`}
      {...props}
    >
      {children}
    </span>
  );
}

export default Pill;
