import React, { useState } from 'react';
import { useAuth, type UserRole } from '../../lib/auth';
import { ThemeToggle } from '../ThemeToggle';

interface DataSourceOption {
  id: string;
  name: string;
  badge: string;
  isDemo?: boolean;
}

const AVAILABLE_DATASOURCES: DataSourceOption[] = [
  { id: 'retail_demo', name: 'Charminar Mart Demo', badge: 'Demo DB', isDemo: true },
  { id: 'custom_pg', name: 'South Retail Replica', badge: 'External', isDemo: false },
];

/**
 * Top Application Bar.
 *
 * Includes:
 * - Datasource switcher with status indicator.
 * - Theme toggle (Light/Dark).
 * - User menu with role indicator and logout button.
 */
export function TopBar(): React.ReactElement {
  const { user, logout, setRole } = useAuth();
  const [selectedDs, setSelectedDs] = useState<string>('retail_demo');
  const [userMenuOpen, setUserMenuOpen] = useState<boolean>(false);

  const activeDs = AVAILABLE_DATASOURCES.find((ds) => ds.id === selectedDs) || AVAILABLE_DATASOURCES[0];

  return (
    <header className="h-16 bg-paper/80 backdrop-blur-md border-b border-line px-4 lg:px-8 flex items-center justify-between sticky top-0 z-20">
      {/* Left: Datasource Switcher */}
      <div className="flex items-center gap-3">
        <div className="flex items-center gap-2 px-3 py-1.5 rounded-full border border-line bg-oat/50 text-xs font-sans">
          <span className="w-2 h-2 rounded-full bg-mint animate-pulse" title="Connected" />
          <span className="text-moss-soft hidden sm:inline">Active Datasource:</span>
          <select
            value={selectedDs}
            onChange={(e) => setSelectedDs(e.target.value)}
            className="bg-transparent font-medium text-moss-ink focus:outline-none cursor-pointer"
            aria-label="Active Datasource"
          >
            {AVAILABLE_DATASOURCES.map((ds) => (
              <option key={ds.id} value={ds.id}>
                {ds.name} ({ds.badge})
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Right: Theme Toggle & User Menu */}
      <div className="flex items-center gap-3">
        <ThemeToggle />

        {/* User Menu */}
        <div className="relative">
          <button
            type="button"
            onClick={() => setUserMenuOpen((prev) => !prev)}
            className="flex items-center gap-2.5 px-3 py-1.5 rounded-full border border-line bg-paper hover:bg-oat transition-colors text-xs font-sans text-moss-ink"
            aria-expanded={userMenuOpen}
            aria-haspopup="true"
          >
            <span className="w-5 h-5 rounded-full bg-caramel/20 text-caramel flex items-center justify-center font-bold text-[10px]">
              {user ? user.email.charAt(0).toUpperCase() : 'U'}
            </span>
            <span className="hidden md:inline font-medium truncate max-w-[140px]">
              {user?.email || 'Guest'}
            </span>
            <span
              className={`px-1.5 py-0.5 rounded text-[10px] uppercase font-mono font-bold tracking-wider ${
                user?.role === 'admin'
                  ? 'bg-rose text-danger'
                  : user?.role === 'analyst'
                  ? 'bg-lilac text-lilac-deep'
                  : 'bg-oat text-moss-soft'
              }`}
            >
              {user?.role || 'viewer'}
            </span>
          </button>

          {/* User Dropdown Menu */}
          {userMenuOpen && (
            <div
              className="absolute right-0 mt-2 w-64 rounded-xl bg-paper border border-line shadow-warm p-3 z-50 text-xs font-sans"
              role="menu"
            >
              <div className="px-2 py-1.5 border-b border-line mb-2">
                <p className="font-semibold text-espresso truncate">{user?.email}</p>
                <p className="text-moss-soft text-[11px] capitalize">Current Role: {user?.role}</p>
              </div>

              {/* In-Memory Role Switcher for Verification & Testing */}
              <div className="px-2 py-1.5 mb-2">
                <p className="text-[10px] font-mono uppercase text-moss-soft mb-1">
                  Switch In-Memory Role:
                </p>
                <div className="grid grid-cols-3 gap-1">
                  {(['viewer', 'analyst', 'admin'] as UserRole[]).map((r) => (
                    <button
                      key={r}
                      type="button"
                      onClick={() => {
                        setRole(r);
                        setUserMenuOpen(false);
                      }}
                      className={`px-2 py-1 rounded text-[11px] capitalize transition-colors ${
                        user?.role === r
                          ? 'bg-moss-ink text-oat font-bold'
                          : 'bg-oat/60 text-moss-ink hover:bg-oat'
                      }`}
                    >
                      {r}
                    </button>
                  ))}
                </div>
              </div>

              <div className="pt-2 border-t border-line">
                <button
                  type="button"
                  onClick={() => {
                    logout();
                    setUserMenuOpen(false);
                  }}
                  className="w-full text-left px-2 py-1.5 rounded text-danger hover:bg-rose/20 transition-colors font-medium"
                  role="menuitem"
                >
                  Log Out
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}

export default TopBar;
