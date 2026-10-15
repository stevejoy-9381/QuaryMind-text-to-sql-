import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { ThemeProvider } from './lib/theme';
import { Styleguide } from './pages/Styleguide';

/** Root application component initializing ThemeProvider and React Router navigation. */
export function App(): React.ReactElement {
  // WHY: Routes default to /styleguide for Design System demonstration during development phase
  return (
    <ThemeProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/styleguide" element={<Styleguide />} />
          <Route path="/" element={<Navigate to="/styleguide" replace />} />
          <Route path="*" element={<Navigate to="/styleguide" replace />} />
        </Routes>
      </BrowserRouter>
    </ThemeProvider>
  );
}

export default App;
