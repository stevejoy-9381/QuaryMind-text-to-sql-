import React from 'react';

export type BadgeVariant = 'success' | 'warning' | 'danger' | 'info' | 'neutral';

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant;
  dot?: boolean;
}

const variantStyles: Record<BadgeVariant, { container: string; dot: string }> = {
  // WHY: Badges use locked Oat Studio semantic pastels with deep text hues for contrast
  success: { container: 'bg-mint text-mint-deep border-mint-deep/20', dot: 'bg-mint-deep' },
  warning: { container: 'bg-butter text-warning border-warning/20', dot: 'bg-warning' },
  danger: { container: 'bg-rose text-danger border-danger/20', dot: 'bg-danger' },
  info: { container: 'bg-lilac text-lilac-deep border-lilac-deep/20', dot: 'bg-lilac-deep' },
  neutral: { container: 'bg-paper text-moss-soft border-line', dot: 'bg-moss-soft' },
};

/** Render a status badge indicator with optional colored indicator dot. */
export function Badge({
  variant = 'neutral',
  dot = false,
  className = '',
  children,
  ...props
}: BadgeProps): React.ReactElement {
  const current = variantStyles[variant];
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-input text-xs font-sans font-medium border ${current.container} ${className}`}
      {...props}
    >
      {dot && <span className={`w-1.5 h-1.5 rounded-full ${current.dot}`} />}
      {children}
    </span>
  );
}

export default Badge;
