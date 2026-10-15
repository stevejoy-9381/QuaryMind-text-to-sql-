import React from 'react';

export interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  error?: string;
  helperText?: string;
}

/** Render a text input field adhering to 14px radius and lilac focus ring rules. */
export function Input({
  label,
  error,
  helperText,
  id,
  className = '',
  disabled,
  ...props
}: InputProps): React.ReactElement {
  const inputId = id || (label ? label.toLowerCase().replace(/\s+/g, '-') : undefined);

  // WHY: Lilac-deep is designated for links and focus rings across the app
  return (
    <div className="flex flex-col gap-1.5 w-full">
      {label && (
        <label htmlFor={inputId} className="text-sm font-sans font-medium text-moss-ink">
          {label}
        </label>
      )}
      <input
        id={inputId}
        disabled={disabled}
        className={`w-full px-3.5 py-2.5 rounded-input bg-paper text-moss-ink border text-base font-sans transition-all duration-fast placeholder:text-moss-soft/60 focus:outline-none focus:ring-2 focus:ring-lilac-deep/40 focus:border-lilac-deep disabled:opacity-50 disabled:bg-oat ${
          error ? 'border-danger focus:ring-danger/30' : 'border-line'
        } ${className}`}
        {...props}
      />
      {error && <span className="text-xs text-danger font-sans">{error}</span>}
      {!error && helperText && <span className="text-xs text-moss-soft font-sans">{helperText}</span>}
    </div>
  );
}

export default Input;
