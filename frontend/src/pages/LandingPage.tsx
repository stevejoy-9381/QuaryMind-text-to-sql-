import React from 'react';
import AnnouncementBar from '../components/landing/AnnouncementBar';
import Header from '../components/landing/Header';
import HeroSection from '../components/landing/HeroSection';
import DemoSection from '../components/landing/DemoSection';
import FeaturesSection from '../components/landing/FeaturesSection';
import PhilosophySection from '../components/landing/PhilosophySection';
import Footer from '../components/landing/Footer';

/** Render the complete QueryMind landing page in the Roastery design palette. */
export function LandingPage(): React.ReactElement {
  const scrollToDemo = () => {
    const el = document.getElementById('demo');
    if (el) {
      el.scrollIntoView({ behavior: 'smooth' });
    }
  };

  // WHY: Page uses Roastery base classes: bg-cream, text-espresso, selection:bg-roast selection:text-cream
  return (
    <div className="bg-cream text-espresso selection:bg-roast selection:text-cream min-h-screen font-sans">
      <AnnouncementBar />
      <Header onExploreDemo={scrollToDemo} />
      <main>
        <HeroSection onExploreDemo={scrollToDemo} />
        <DemoSection />
        <FeaturesSection />
        <PhilosophySection />
      </main>
      <Footer />
    </div>
  );
}

export default LandingPage;
