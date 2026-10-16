import React from 'react';
import { Outlet } from 'react-router-dom';
import { Sidebar } from './Sidebar';
import { TopBar } from './TopBar';

/**
 * Main authenticated application frame.
 *
 * Structure:
 * - Left: Sticky responsive Sidebar (260px desktop, 72px tablet, bottom bar mobile).
 * - Right: TopBar with active datasource and theme toggle, plus scrollable Outlet content.
 */
export function AppLayout(): React.ReactElement {
  return (
    <div className="flex min-h-screen bg-oat text-moss-ink antialiased">
      {/* Left Navigation Sidebar */}
      <Sidebar />

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0 pb-16 sm:pb-0">
        <TopBar />
        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-content w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

export default AppLayout;
