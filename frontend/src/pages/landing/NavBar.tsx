import React, { useState } from 'react';
import { Link } from 'react-router-dom';

/**
 * Section 1: Floating Navigation Bar.
 *
 * Characteristics:
 * - Floating pill centered over oat background.
 * - Paper background with soft shadow and subtle line border.
 * - Wordmark 'QueryMind' in Instrument Serif.
 * - Mobile drawer navigation for screens < 768px.
 */
export function NavBar(): React.ReactElement {
  const [drawerOpen, setDrawerOpen] = useState<boolean>(false);

  const navLinks = [
    { label: 'How it works', href: '#how-it-works' },
    { label: 'Features', href: '#features' },
    { label: 'Safety', href: '#safety' },
    { label: 'Live examples', href: '#live-examples' },
    { label: 'FAQ', href: '#faq' },
  ];

  return (
    <>
      <header className="sticky top-4 z-40 px-4 sm:px-6 max-w-content mx-auto w-full pt-2">
        <div className="bg-paper border border-line rounded-full shadow-soft px-4 sm:px-6 py-2.5 sm:py-3 flex items-center justify-between transition-all">
          {/* Brand Wordmark */}
          <a href="#" className="flex items-center gap-2.5">
            <span className="w-8 h-8 rounded-full bg-moss-ink text-oat flex items-center justify-center font-serif text-lg font-bold shadow-soft">
              Q
            </span>
            <span className="font-serif text-2xl tracking-tight text-espresso font-semibold">
              QueryMind
            </span>
          </a>

          {/* Desktop Nav Links */}
          <nav className="hidden md:flex items-center gap-6 text-sm font-sans font-medium text-moss-soft">
            {navLinks.map((link) => (
              <a
                key={link.label}
                href={link.href}
                className="hover:text-espresso transition-colors"
              >
                {link.label}
              </a>
            ))}
          </nav>

          {/* Right Action Buttons */}
          <div className="hidden sm:flex items-center gap-3">
            <Link
              to="/login"
              className="px-4 py-2 rounded-full text-xs font-sans font-medium text-moss-ink hover:text-espresso hover:bg-oat/60 transition-colors"
            >
              Log in
            </Link>
            <a
              href="#live-examples"
              className="px-4 py-2 rounded-full bg-flare text-oat text-xs font-sans font-medium hover:opacity-90 active:scale-[0.98] transition-all shadow-soft"
            >
              Try the demo
            </a>
          </div>

          {/* Mobile Drawer Hamburger Button */}
          <button
            type="button"
            onClick={() => setDrawerOpen(true)}
            className="md:hidden p-2 rounded-full text-moss-ink hover:bg-oat/60 transition-colors"
            aria-label="Open mobile navigation drawer"
          >
            <svg
              className="w-5 h-5"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
              aria-hidden="true"
            >
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 6h16M4 12h16M4 18h16" />
            </svg>
          </button>
        </div>
      </header>

      {/* Mobile Drawer Overlay */}
      {drawerOpen && (
        <div
          className="fixed inset-0 z-50 bg-moss-ink/40 backdrop-blur-sm transition-opacity"
          onClick={() => setDrawerOpen(false)}
        >
          <div
            className="fixed inset-y-0 right-0 w-full max-w-xs bg-paper border-l border-line p-6 flex flex-col justify-between shadow-warm"
            onClick={(e) => e.stopPropagation()}
          >
            <div>
              <div className="flex items-center justify-between pb-6 border-b border-line mb-6">
                <span className="font-serif text-2xl text-espresso font-semibold">
                  QueryMind
                </span>
                <button
                  type="button"
                  onClick={() => setDrawerOpen(false)}
                  className="p-1 rounded-full text-moss-soft hover:text-espresso"
                  aria-label="Close drawer"
                >
                  <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12" />
                  </svg>
                </button>
              </div>

              <nav className="flex flex-col space-y-4 font-sans text-base text-moss-ink">
                {navLinks.map((link) => (
                  <a
                    key={link.label}
                    href={link.href}
                    onClick={() => setDrawerOpen(false)}
                    className="py-1 hover:text-flare transition-colors"
                  >
                    {link.label}
                  </a>
                ))}
              </nav>
            </div>

            <div className="flex flex-col gap-3 pt-6 border-t border-line">
              <Link
                to="/login"
                className="w-full text-center py-2.5 rounded-full border border-line text-sm font-sans font-medium text-moss-ink hover:bg-oat"
              >
                Log in
              </Link>
              <Link
                to="/app"
                className="w-full text-center py-2.5 rounded-full bg-flare text-oat text-sm font-sans font-medium hover:opacity-90 shadow-soft"
              >
                Try the live demo
              </Link>
            </div>
          </div>
        </div>
      )}
    </>
  );
}

export default NavBar;
