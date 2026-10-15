import React from 'react';

export type ButtonVariant = 'flare' | 'ink' | 'soft' | 'ghost';
export type ButtonSize = 'sm' | 'md' | 'lg';

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  fullWidth?: boolean;
}

const variantStyles: Record<ButtonVariant, string> = {
  // WHY: Flare is strictly reserved for the single primary call-to-action on the screen
  flare: 'bg-flare text-paper hover:opacity-90 shadow-soft',
  ink: 'bg-moss-ink text-paper hover:opacity-90 shadow-soft',
  soft: 'bg-paper text-moss-ink border border-line hover:bg-oat',
  ghost: 'bg-transparent text-moss-ink hover:bg-paper border border-transparent',
};

const sizeStyles: Record<ButtonSize, string> = {
  sm: 'px-3 py-1.5 text-sm',
  md: 'px-4 py-2 text-base',
  lg: 'px-6 py-3 text-lg',
};

/** Render a stylized button adhering to Oat Studio tokens and motion timing. */
export function Button({
  variant = 'ink',
  size = 'md',
  fullWidth = false,
  className = '',
  disabled,
  children,
  ...props
}: ButtonProps): React.ReactElement {
  return (
    <button
      type={props.type || 'button'}
      disabled={disabled}
      className={`inline-flex items-center justify-center font-sans font-medium rounded-input transition-all duration-fast ease-out active:scale-[0.99] disabled:opacity-50 disabled:pointer-events-none ${variantStyles[variant]} ${sizeStyles[size]} ${fullWidth ? 'w-full' : ''} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}

export default Button;
