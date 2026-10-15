import React from 'react';

/** Render the page footer with cream background, biscuit top border, and roast text. */
export function Footer(): React.ReactElement {
  return (
    <footer className="bg-cream border-t border-biscuit py-16 px-6 lg:px-12 text-roast font-sans">
      <div className="max-w-content mx-auto flex flex-col md:flex-row items-start md:items-center justify-between gap-8">
        {/* Brand Column */}
        <div className="flex flex-col gap-2">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-xl bg-espresso text-cream flex items-center justify-center font-serif text-lg font-bold">
              Q
            </div>
            <span className="font-serif text-2xl font-bold text-espresso">QueryMind</span>
          </div>
          <p className="text-xs text-roast/80 max-w-sm mt-1">
            Natural language SQL interface for PostgreSQL with deterministic agent state execution and AST validation.
          </p>
        </div>

        {/* Links */}
        <div className="flex flex-wrap items-center gap-8 text-sm font-medium">
          <a href="#demo" className="hover:text-espresso transition-colors">Demo</a>
          <a href="#features" className="hover:text-espresso transition-colors">Architecture</a>
          <a href="#philosophy" className="hover:text-espresso transition-colors">Security</a>
          <a href="/styleguide" className="hover:text-espresso transition-colors">Styleguide</a>
        </div>

        {/* Status / Copyright */}
        <div className="flex flex-col items-start md:items-end gap-1 text-xs text-roast/80">
          <span className="font-mono text-latte">Locked Stack: Python 3.11 • React 18 • PG 16</span>
          <span>&copy; {new Date().getFullYear()} QueryMind Inc. All rights reserved.</span>
        </div>
      </div>
    </footer>
  );
}

export default Footer;
