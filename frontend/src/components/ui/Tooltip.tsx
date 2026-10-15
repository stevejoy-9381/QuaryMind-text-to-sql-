import React, { useState } from 'react';

export interface TooltipProps {
  content: string;
  children: React.ReactNode;
  position?: 'top' | 'bottom';
  className?: string;
}

/** Render a hover tooltip using moss-ink background, paper text, and 180ms transitions. */
export function Tooltip({
  content,
  children,
  position = 'top',
  className = '',
}: TooltipProps): React.ReactElement {
  const [isVisible, setIsVisible] = useState(false);

  // WHY: Tooltips use moss-ink surface and paper text for high legibility over panels
  const positionClass =
    position === 'top'
      ? 'bottom-full left-1/2 -translate-x-1/2 mb-2'
      : 'top-full left-1/2 -translate-x-1/2 mt-2';

  return (
    <div
      className={`relative inline-block ${className}`}
      onMouseEnter={() => setIsVisible(true)}
      onMouseLeave={() => setIsVisible(false)}
      onFocus={() => setIsVisible(true)}
      onBlur={() => setIsVisible(false)}
    >
      {children}
      {isVisible && (
        <div
          role="tooltip"
          className={`absolute ${positionClass} z-40 px-2.5 py-1 rounded-sm bg-moss-ink text-paper text-xs font-sans whitespace-nowrap shadow-soft pointer-events-none transition-opacity duration-fast`}
        >
          {content}
        </div>
      )}
    </div>
  );
}

export default Tooltip;
