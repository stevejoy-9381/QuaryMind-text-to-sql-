import React from 'react';

export interface TabItem {
  id: string;
  label: string;
  badge?: string | number;
}

export interface TabsProps {
  items: TabItem[];
  activeId: string;
  onChange: (id: string) => void;
  className?: string;
}

/** Render a tab bar using Oat Studio pill container and motion tokens. */
export function Tabs({
  items,
  activeId,
  onChange,
  className = '',
}: TabsProps): React.ReactElement {
  // WHY: The segmented tab container uses line borders and subtle paper surfaces
  return (
    <div className={`inline-flex p-1 bg-oat border border-line rounded-pill gap-1 ${className}`}>
      {items.map((tab) => {
        const isActive = tab.id === activeId;
        return (
          <button
            key={tab.id}
            type="button"
            onClick={() => onChange(tab.id)}
            className={`inline-flex items-center gap-2 px-4 py-1.5 rounded-pill text-sm font-sans font-medium transition-all duration-fast ${
              isActive
                ? 'bg-paper text-moss-ink shadow-soft'
                : 'text-moss-soft hover:text-moss-ink hover:bg-paper/50'
            }`}
          >
            <span>{tab.label}</span>
            {tab.badge !== undefined && (
              <span className={`text-xs px-1.5 py-0.2 rounded-pill ${isActive ? 'bg-lilac text-lilac-deep' : 'bg-line text-moss-soft'}`}>
                {tab.badge}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}

export default Tabs;
