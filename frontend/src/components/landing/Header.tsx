import React from 'react';

export interface HeaderProps {
  onExploreDemo?: () => void;
}

/** Render sticky navigation header with 90% cream background and biscuit bottom border. */
export function Header({ onExploreDemo }: HeaderProps): React.ReactElement {
  // WHY: Sticky navigation uses 90% cream with backdrop-blur for tactile layer separation
  return (
    <header className="sticky top-0 z-40 bg-cream/90 backdrop-blur-md border-b border-biscuit/60 px-6 lg:px-12 py-4 transition-colors">
      <div className="max-w-content mx-auto flex items-center justify-between">
        {/* Brand Logo */}
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-espresso text-cream flex items-center justify-center font-serif text-xl font-bold shadow-warm">
            Q
          </div>
          <span className="font-serif text-2xl font-bold tracking-tight text-espresso">
            QueryMind
          </span>
        </div>

        {/* Navigation Links */}
        <nav className="hidden md:flex items-center gap-8 text-sm font-sans text-roast/90 font-medium">
          <a href="#demo" className="hover:text-espresso transition-colors">Interactive Demo</a>
          <a href="#features" className="hover:text-espresso transition-colors">Architecture</a>
          <a href="#philosophy" className="hover:text-espresso transition-colors">Security Model</a>
          <a href="/styleguide" className="text-latte hover:text-espresso transition-colors">Styleguide</a>
        </nav>

        {/* Header CTA */}
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={onExploreDemo}
            className="px-5 py-2.5 rounded-2xl bg-espresso text-cream text-sm font-sans font-medium hover:bg-roast shadow-warm active:scale-95 transition-all duration-fast"
          >
            Launch QueryMind
          </button>
        </div>
      </div>
    </header>
  );
}

export default Header;
