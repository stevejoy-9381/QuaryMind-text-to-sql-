import React from 'react';

export interface SelectOption {
  value: string;
  label: string;
}

export interface SelectProps extends React.SelectHTMLAttributes<HTMLSelectElement> {
  label?: string;
  error?: string;
  helperText?: string;
  options: SelectOption[];
}

/** Render a dropdown selector conforming to Oat Studio 14px radius and tokens. */
export function Select({
  label,
  error,
  helperText,
  options,
  id,
  className = '',
  disabled,
  ...props
}: SelectProps): React.ReactElement {
  const selectId = id || (label ? label.toLowerCase().replace(/\s+/g, '-') : undefined);

  return (
    <div className="flex flex-col gap-1.5 w-full">
      {label && (
        <label htmlFor={selectId} className="text-sm font-sans font-medium text-moss-ink">
          {label}
        </label>
      )}
      <select
        id={selectId}
        disabled={disabled}
        className={`w-full px-3.5 py-2.5 rounded-input bg-paper text-moss-ink border text-base font-sans transition-all duration-fast focus:outline-none focus:ring-2 focus:ring-lilac-deep/40 focus:border-lilac-deep disabled:opacity-50 disabled:bg-oat ${
          error ? 'border-danger focus:ring-danger/30' : 'border-line'
        } ${className}`}
        {...props}
      >
        {options.map((opt) => (
          <option key={opt.value} value={opt.value} className="bg-paper text-moss-ink">
            {opt.label}
          </option>
        ))}
      </select>
      {error && <span className="text-xs text-danger font-sans">{error}</span>}
      {!error && helperText && <span className="text-xs text-moss-soft font-sans">{helperText}</span>}
    </div>
  );
}

export default Select;
