import React from 'react';

export type ToastType = 'success' | 'warning' | 'danger' | 'info';

export interface ToastProps {
  type?: ToastType;
  title: string;
  message?: string;
  onDismiss?: () => void;
  className?: string;
}

const typeStyles: Record<ToastType, { border: string; bg: string; text: string; icon: string }> = {
  // WHY: Toast variants use domain pastels paired with corresponding deep text accents
  success: { border: 'border-mint-deep/30', bg: 'bg-mint', text: 'text-mint-deep', icon: '✓' },
  warning: { border: 'border-warning/30', bg: 'bg-butter', text: 'text-warning', icon: '⚠' },
  danger: { border: 'border-danger/30', bg: 'bg-rose', text: 'text-danger', icon: '!' },
  info: { border: 'border-lilac-deep/30', bg: 'bg-lilac', text: 'text-lilac-deep', icon: 'ℹ' },
};

/** Render an alert or notification toast adhering to the Oat Studio palette. */
export function Toast({
  type = 'info',
  title,
  message,
  onDismiss,
  className = '',
}: ToastProps): React.ReactElement {
  const current = typeStyles[type];

  return (
    <div
      role="status"
      className={`flex items-start gap-3 p-4 rounded-input border shadow-soft bg-paper ${current.border} ${className}`}
    >
      <div className={`w-6 h-6 rounded-pill flex items-center justify-center font-mono text-xs font-bold ${current.bg} ${current.text}`}>
        {current.icon}
      </div>
      <div className="flex-1">
        <h4 className="text-sm font-sans font-semibold text-moss-ink">{title}</h4>
        {message && <p className="text-xs font-sans text-moss-soft mt-0.5">{message}</p>}
      </div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          className="text-moss-soft hover:text-moss-ink p-1 rounded-sm transition-colors text-xs"
          aria-label="Dismiss toast"
        >
          ✕
        </button>
      )}
    </div>
  );
}

export default Toast;
