import React from 'react';
import { NavBar } from './landing/NavBar';
import { Hero } from './landing/Hero';
import { SafetyStrip } from './landing/SafetyStrip';
import { ProblemPanel } from './landing/ProblemPanel';
import { HowItWorks } from './landing/HowItWorks';
import { FeatureGrid } from './landing/FeatureGrid';
import { LiveExamples } from './landing/LiveExamples';
import { EvaluationPanel } from './landing/EvaluationPanel';
import { SecurityPanel } from './landing/SecurityPanel';
import { ArchitectureStrip } from './landing/ArchitectureStrip';
import { FaqAccordion } from './landing/FaqAccordion';
import { FinalCta } from './landing/FinalCta';
import { LandingFooter } from './landing/LandingFooter';
import { ScrollReveal } from './landing/ScrollReveal';

/**
 * Public Landing Page in the Oat Studio Palette.
 *
 * Characteristics:
 * - Page background oat.
 * - Sections alternate between plain oat and large rounded panels (36px radius) in pastel colours.
 * - Headings in Instrument Serif, body in DM Sans, SQL in JetBrains Mono.
 * - Scroll reveals via IntersectionObserver (disabled under prefers-reduced-motion).
 * - Fully responsive across 360px, 768px, 1024px, and 1440px.
 */
export function Landing(): React.ReactElement {
  return (
    <div className="bg-oat text-moss-ink min-h-screen selection:bg-moss-ink selection:text-oat antialiased overflow-x-hidden font-sans">
      {/* 1. Floating Pill NavBar */}
      <NavBar />

      <main className="space-y-4 sm:space-y-8">
        {/* 2. Hero */}
        <ScrollReveal>
          <Hero />
        </ScrollReveal>

        {/* 3. Safety Strip */}
        <ScrollReveal>
          <SafetyStrip />
        </ScrollReveal>

        {/* 4. Problem Panel (Butter) */}
        <ScrollReveal>
          <ProblemPanel />
        </ScrollReveal>

        {/* 5. How It Works (Lilac, Mint, Peach, Rose) */}
        <ScrollReveal>
          <HowItWorks />
        </ScrollReveal>

        {/* 6. Feature Grid (12 Cards in 3 Columns) */}
        <ScrollReveal>
          <FeatureGrid />
        </ScrollReveal>

        {/* 7. Live Examples (Mint Panel) */}
        <ScrollReveal>
          <LiveExamples />
        </ScrollReveal>

        {/* 8. Evaluation Panel (Butter Panel) */}
        <ScrollReveal>
          <EvaluationPanel />
        </ScrollReveal>

        {/* 9. Security Panel (Rose Panel) */}
        <ScrollReveal>
          <SecurityPanel />
        </ScrollReveal>

        {/* 10. Architecture Strip (Lilac Boxes with Moss-Ink Arrows) */}
        <ScrollReveal>
          <ArchitectureStrip />
        </ScrollReveal>

        {/* 11. FAQ Accordion (Paper Cards) */}
        <ScrollReveal>
          <FaqAccordion />
        </ScrollReveal>

        {/* 12. Final CTA (Moss-Ink Panel with Oat Text) */}
        <ScrollReveal>
          <FinalCta />
        </ScrollReveal>
      </main>

      {/* 13. Landing Footer */}
      <LandingFooter />
    </div>
  );
}

export { Landing as LandingPage };
export default Landing;
