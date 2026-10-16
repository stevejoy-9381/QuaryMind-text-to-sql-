import React from 'react';
import { Link } from 'react-router-dom';

/**
 * 404 Not Found Page.
 *
 * Characteristics:
 * - Oat background
 * - Giant serif '404'
 * - Peach blob decorative element
 * - Text: 'That page took a wrong join.'
 * - Ink button navigating home
 */
export function NotFound(): React.ReactElement {
  return (
    <main
      role="main"
      className="min-h-screen bg-oat flex flex-col items-center justify-center p-6 text-center relative overflow-hidden"
    >
      {/* Peach Blob Graphic Element */}
      <div
        aria-hidden="true"
        className="w-72 h-72 sm:w-96 sm:h-96 rounded-full bg-peach/40 blur-3xl absolute -z-10 animate-pulse pointer-events-none"
      />

      <div className="max-w-md w-full space-y-6 relative z-10">
        {/* Giant Serif '404' */}
        <h1 className="font-heading text-8xl sm:text-9xl text-espresso font-normal tracking-tight leading-none select-none">
          404
        </h1>

        {/* Text 'That page took a wrong join.' */}
        <div className="space-y-2">
          <p className="font-heading text-2xl sm:text-3xl text-moss-ink">
            That page took a wrong join.
          </p>
          <p className="font-sans text-sm text-moss-soft max-w-xs mx-auto leading-relaxed">
            The table, route, or resource you queried doesn't exist in our schema dictionary.
          </p>
        </div>

        {/* Ink Button Home */}
        <div className="pt-4">
          <Link
            to="/"
            className="inline-flex items-center justify-center font-sans font-medium text-base px-6 py-3 rounded-input bg-moss-ink text-paper hover:opacity-90 shadow-soft transition-all duration-fast active:scale-[0.99] focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:ring-moss-ink focus:outline-none"
          >
            Return to Home
          </Link>
        </div>
      </div>
    </main>
  );
}

export default NotFound;
