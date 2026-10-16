import React from 'react';

/**
 * Section 3: Safety Strip.
 *
 * Characteristics:
 * - Row of rose pills highlighting core trust guarantees.
 * - Perfectly responsive on mobile and desktop.
 */
export function SafetyStrip(): React.ReactElement {
  const safetyPills = [
    'Read-only by design',
    'Every SQL validated',
    'Every query logged',
    'Role-based access',
  ];

  return (
    <section id="safety" className="py-6 px-4 sm:px-6 max-w-content mx-auto w-full">
      <div className="flex flex-wrap items-center justify-center gap-3 sm:gap-4">
        {safetyPills.map((pill) => (
          <div
            key={pill}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-rose/40 border border-rose text-moss-ink text-xs sm:text-sm font-sans font-medium transition-all hover:bg-rose/60 cursor-default"
          >
            <span className="w-1.5 h-1.5 rounded-full bg-danger" aria-hidden="true" />
            <span>{pill}</span>
          </div>
        ))}
      </div>
    </section>
  );
}

export default SafetyStrip;
