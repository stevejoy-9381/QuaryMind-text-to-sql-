import React from 'react';
import { useTheme } from '../lib/theme';

export interface ThemeToggleProps {
  className?: string;
}

/** Render a button that switches between light and dark themes using React context. */
export function ThemeToggle({ className = '' }: ThemeToggleProps): React.ReactElement {
  const { theme, toggleTheme } = useTheme();

  // WHY: Displays state indicators without external icon dependencies
  const isDark = theme === 'dark';

  return (
    <button
      type="button"
      onClick={toggleTheme}
      aria-label={`Switch to ${isDark ? 'light' : 'dark'} mode`}
      className={`inline-flex items-center gap-2 px-3.5 py-1.5 rounded-pill border border-line bg-paper text-moss-ink text-xs font-sans font-medium transition-all duration-fast hover:bg-oat shadow-soft active:scale-[0.98] ${className}`}
    >
      <span className="w-2 h-2 rounded-pill bg-flare" />
      <span>{isDark ? 'Night Theme' : 'Oat Light'}</span>
      <span className="text-moss-soft text-[10px] uppercase font-mono">
        ({isDark ? 'dark' : 'light'})
      </span>
    </button>
  );
}

export default ThemeToggle;
