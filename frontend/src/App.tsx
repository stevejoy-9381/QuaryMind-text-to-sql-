import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { ThemeProvider } from './lib/theme';
import { Styleguide } from './pages/Styleguide';
import { LandingPage } from './pages/LandingPage';

/** Root application component with routing for the Roastery Landing Page and Styleguide. */
export function App(): React.ReactElement {
  return (
    <ThemeProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/styleguide" element={<Styleguide />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </ThemeProvider>
  );
}

export default App;
