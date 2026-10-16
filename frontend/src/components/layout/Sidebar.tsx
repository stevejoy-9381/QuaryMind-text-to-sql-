import React from 'react';
import { NavLink } from 'react-router-dom';
import { useAuth } from '../../lib/auth';

interface NavItem {
  name: string;
  path: string;
  dotColor: string; // Tailwind class
  adminOnly?: boolean;
}

const NAV_ITEMS: NavItem[] = [
  { name: 'Chat', path: '/app', dotColor: 'bg-lilac' },
  { name: 'History', path: '/app/history', dotColor: 'bg-peach' },
  { name: 'Saved', path: '/app/saved', dotColor: 'bg-peach' },
  { name: 'Data sources', path: '/app/sources', dotColor: 'bg-mint' },
  { name: 'Evals', path: '/app/evals', dotColor: 'bg-butter' },
  { name: 'Ops', path: '/app/ops', dotColor: 'bg-butter' },
  { name: 'Settings', path: '/app/settings', dotColor: 'bg-moss-soft' },
  { name: 'Admin', path: '/app/admin/users', dotColor: 'bg-rose', adminOnly: true },
];

/**
 * Responsive Application Sidebar.
 *
 * Sizing rules:
 * - Desktop (>= 1024px): 260px width with labels and color dots.
 * - Tablet (< 1024px): Collapses to 72px icons.
 * - Mobile (< 640px): Becomes a fixed bottom bar.
 *
 * Active item styling:
 * - Moss-ink pill with oat text.
 */
export function Sidebar(): React.ReactElement {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';

  const visibleItems = NAV_ITEMS.filter((item) => !item.adminOnly || isAdmin);

  return (
    <>
      {/* Desktop & Tablet Sidebar */}
      <aside
        className="hidden sm:flex flex-col flex-shrink-0 bg-paper border-r border-line transition-all duration-200 z-30 lg:w-[260px] sm:w-[72px] h-screen sticky top-0"
        aria-label="Application Navigation"
      >
        {/* Brand Header */}
        <div className="flex items-center h-16 px-4 lg:px-6 border-b border-line">
          <NavLink to="/app" className="flex items-center gap-2.5 overflow-hidden">
            <span className="w-8 h-8 rounded-full bg-moss-ink text-oat flex items-center justify-center font-serif text-lg font-bold flex-shrink-0 shadow-soft">
              Q
            </span>
            <span className="font-serif text-xl tracking-tight text-espresso font-semibold hidden lg:inline">
              QueryMind
            </span>
          </NavLink>
        </div>

        {/* Navigation Items List */}
        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
          {visibleItems.map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === '/app'}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3.5 py-2.5 rounded-full transition-all text-sm font-sans ${
                  isActive
                    ? 'bg-moss-ink text-oat font-medium shadow-soft'
                    : 'text-moss-ink hover:bg-oat/60 hover:text-espresso'
                }`
              }
              title={item.name}
            >
              {/* Color Dot Indicator */}
              <span
                className={`w-2.5 h-2.5 rounded-full flex-shrink-0 ${item.dotColor} border border-espresso/15`}
                aria-hidden="true"
              />
              <span className="hidden lg:inline truncate">{item.name}</span>
            </NavLink>
          ))}
        </nav>

        {/* Footer info (desktop) */}
        <div className="p-4 border-t border-line hidden lg:block text-xs text-moss-soft font-mono">
          <div className="flex items-center justify-between">
            <span>QueryMind v0.1</span>
            <span className="inline-block w-2 h-2 rounded-full bg-mint" title="Online" />
          </div>
        </div>
      </aside>

      {/* Mobile Bottom Navigation Bar (< 640px) */}
      <nav
        className="sm:hidden fixed bottom-0 left-0 right-0 h-16 bg-paper border-t border-line flex items-center justify-around px-2 z-40 shadow-warm"
        aria-label="Mobile Navigation"
      >
        {visibleItems.map((item) => (
          <NavLink
            key={item.path}
            to={item.path}
            end={item.path === '/app'}
            className={({ isActive }) =>
              `flex flex-col items-center justify-center py-1 px-2 rounded-full transition-colors text-[10px] font-sans ${
                isActive ? 'text-moss-ink font-semibold' : 'text-moss-soft hover:text-espresso'
              }`
            }
          >
            <span
              className={`w-3 h-3 rounded-full mb-1 ${item.dotColor} border border-espresso/15`}
              aria-hidden="true"
            />
            <span className="truncate max-w-[50px]">{item.name}</span>
          </NavLink>
        ))}
      </nav>
    </>
  );
}

export default Sidebar;
