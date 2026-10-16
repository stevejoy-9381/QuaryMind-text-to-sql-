import React from 'react';
import { Link, Outlet } from 'react-router-dom';
import { ThemeToggle } from '../ThemeToggle';

/**
 * Public Layout Frame for unauthenticated public pages.
 *
 * Used by:
 * - / (Landing Page)
 * - /login
 * - /signup
 * - /r/:token (Public Shared Report)
 */
export function PublicLayout(): React.ReactElement {
  return (
    <div className="min-h-screen bg-oat text-moss-ink flex flex-col antialiased">
      {/* Public Header */}
      <header className="h-16 bg-paper/80 backdrop-blur-md border-b border-line px-6 lg:px-12 flex items-center justify-between sticky top-0 z-30">
        <Link to="/" className="flex items-center gap-2.5">
          <span className="w-8 h-8 rounded-full bg-moss-ink text-oat flex items-center justify-center font-serif text-lg font-bold shadow-soft">
            Q
          </span>
          <span className="font-serif text-2xl tracking-tight text-espresso font-semibold">
            QueryMind
          </span>
        </Link>

        <div className="flex items-center gap-4">
          <ThemeToggle />
          <Link
            to="/login"
            className="text-xs font-sans font-medium text-moss-ink hover:text-espresso transition-colors"
          >
            Log In
          </Link>
          <Link
            to="/app"
            className="px-4 py-2 rounded-full bg-moss-ink text-oat text-xs font-sans font-medium hover:opacity-90 transition-opacity shadow-soft"
          >
            Launch App
          </Link>
        </div>
      </header>

      {/* Public Content Container */}
      <main className="flex-1">
        <Outlet />
      </main>
    </div>
  );
}

export default PublicLayout;
