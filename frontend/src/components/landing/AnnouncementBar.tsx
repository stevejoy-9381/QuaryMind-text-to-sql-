import React from 'react';

/** Render the top announcement banner with espresso background and oat text. */
export function AnnouncementBar(): React.ReactElement {
  // WHY: Top bar establishes brand tone with darkest espresso ground and subtle oat contrast
  return (
    <div className="bg-espresso text-oat text-xs font-sans py-2.5 px-4 text-center tracking-wide border-b border-biscuit/20">
      <span className="font-medium">
        QueryMind 1.0 is live: Natural language SQL for PostgreSQL with guaranteed read-only safety.
      </span>
      <span className="ml-2 font-mono text-caramel underline cursor-pointer hover:text-oat transition-colors">
        Read the docs &rarr;
      </span>
    </div>
  );
}

export default AnnouncementBar;
