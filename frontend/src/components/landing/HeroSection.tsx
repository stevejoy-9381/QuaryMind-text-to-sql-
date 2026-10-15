import React from 'react';

export interface HeroSectionProps {
  onExploreDemo?: () => void;
}

/** Render the Hero section in cream background with soft radial caramel glow. */
export function HeroSection({ onExploreDemo }: HeroSectionProps): React.ReactElement {
  return (
    <section className="relative bg-cream pt-20 pb-24 px-6 lg:px-12 overflow-hidden border-b border-biscuit/40">
      {/* WHY: The single allowed gradient is a soft caramel glow (15% opacity) behind the hero headline */}
      <div
        className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[400px] pointer-events-none rounded-full blur-3xl opacity-15 bg-caramel"
        aria-hidden="true"
      />

      <div className="relative max-w-content mx-auto text-center flex flex-col items-center">
        {/* Pill Label */}
        <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-oat/70 border border-biscuit text-espresso text-xs font-sans font-semibold uppercase tracking-wider mb-8 shadow-warm">
          <span className="w-2 h-2 rounded-full bg-caramel" />
          <span>Charminar Mart Retail Engine</span>
          <span className="bg-caramel text-cream font-mono font-bold text-[10px] rounded-full px-2 py-0.5">
            PostgreSQL 16
          </span>
        </div>

        {/* Main Headline */}
        <h1 className="font-serif text-5xl md:text-6xl lg:text-7xl font-normal text-espresso leading-[1.08] tracking-tight max-w-4xl mb-6">
          Query your retail databases with <em className="italic text-caramel">clarity</em> and uncompromised safety.
        </h1>

        {/* Subtitle */}
        <p className="font-sans text-lg md:text-xl text-roast/90 leading-relaxed max-w-2xl mb-10">
          Transform questions into validated read-only SQL for branches, inventory, and customer cohorts without writing raw queries or compromising production constraints.
        </p>

        {/* Action Buttons */}
        <div className="flex flex-col sm:flex-row items-center gap-4 w-full sm:w-auto">
          <button
            type="button"
            onClick={onExploreDemo}
            className="w-full sm:w-auto px-8 py-4 rounded-2xl bg-espresso text-cream text-base font-sans font-semibold hover:bg-roast shadow-warm active:scale-95 transition-all duration-fast"
          >
            Explore Interactive Demo
          </button>
          <a
            href="#philosophy"
            className="w-full sm:w-auto px-7 py-4 rounded-2xl bg-oat/80 text-espresso text-base font-sans font-medium border border-biscuit hover:bg-biscuit transition-all duration-fast text-center"
          >
            Review Security Model
          </a>
        </div>
      </div>
    </section>
  );
}

export default HeroSection;
