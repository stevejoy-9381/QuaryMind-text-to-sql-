import React from 'react';
import { Link } from 'react-router-dom';

/**
 * Section 13: Landing Footer.
 *
 * Characteristics:
 * - Oat background with top border.
 * - Columns: Product, Project, Team.
 * - Note: 'Demo data is fictional (Charminar Mart).'
 */
export function LandingFooter(): React.ReactElement {
  return (
    <footer className="bg-oat border-t border-line py-12 sm:py-16 px-4 sm:px-6 lg:px-12 max-w-content mx-auto w-full">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-8 mb-12">
        {/* Brand Column */}
        <div>
          <div className="flex items-center gap-2.5 mb-4">
            <span className="w-7 h-7 rounded-full bg-moss-ink text-oat flex items-center justify-center font-serif text-base font-bold shadow-soft">
              Q
            </span>
            <span className="font-serif text-xl text-espresso font-semibold">
              QueryMind
            </span>
          </div>
          <p className="text-xs font-sans text-moss-soft leading-relaxed max-w-xs mb-4">
            Autonomous multi-turn analytical agent turning natural English into verified SQL, tables, charts, and reasoning.
          </p>
          <p className="text-[11px] font-mono text-moss-soft">
            Demo data is fictional (Charminar Mart).
          </p>
        </div>

        {/* Product Column */}
        <div>
          <h4 className="text-xs font-mono uppercase tracking-wider text-moss-soft mb-3">
            Product
          </h4>
          <ul className="space-y-2 text-xs font-sans text-moss-ink">
            <li>
              <Link to="/app" className="hover:text-espresso transition-colors">
                Chat Workspace
              </Link>
            </li>
            <li>
              <Link to="/app/history" className="hover:text-espresso transition-colors">
                Query History
              </Link>
            </li>
            <li>
              <Link to="/app/sources" className="hover:text-espresso transition-colors">
                Data Sources
              </Link>
            </li>
            <li>
              <Link to="/app/evals" className="hover:text-espresso transition-colors">
                Evaluations
              </Link>
            </li>
          </ul>
        </div>

        {/* Project Column */}
        <div>
          <h4 className="text-xs font-mono uppercase tracking-wider text-moss-soft mb-3">
            Project
          </h4>
          <ul className="space-y-2 text-xs font-sans text-moss-ink">
            <li>
              <a href="#how-it-works" className="hover:text-espresso transition-colors">
                How It Works
              </a>
            </li>
            <li>
              <a href="#features" className="hover:text-espresso transition-colors">
                Safety & Guardrails
              </a>
            </li>
            <li>
              <a href="#live-examples" className="hover:text-espresso transition-colors">
                Live Examples
              </a>
            </li>
            <li>
              <a href="#faq" className="hover:text-espresso transition-colors">
                FAQ & Security
              </a>
            </li>
          </ul>
        </div>

        {/* Team Column */}
        <div>
          <h4 className="text-xs font-mono uppercase tracking-wider text-moss-soft mb-3">
            Team
          </h4>
          <ul className="space-y-2 text-xs font-sans text-moss-ink">
            <li>
              <span className="text-moss-soft">Architecture:</span> Agentic Pipeline
            </li>
            <li>
              <span className="text-moss-soft">Execution:</span> Read-Only Postgres
            </li>
            <li>
              <span className="text-moss-soft">Design System:</span> Oat Studio
            </li>
            <li>
              <span className="text-moss-soft">Status:</span> Production Ready
            </li>
          </ul>
        </div>
      </div>

      <div className="pt-8 border-t border-line/60 flex flex-col sm:flex-row items-center justify-between text-xs font-sans text-moss-soft gap-4">
        <p>&copy; {new Date().getFullYear()} QueryMind. All rights reserved.</p>
        <p className="font-mono text-[11px]">Built with Oat Studio Palette</p>
      </div>
    </footer>
  );
}

export default LandingFooter;
