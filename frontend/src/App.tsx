import React from 'react';
import { BrowserRouter, Routes, Route, useParams } from 'react-router-dom';
import { ThemeProvider } from './lib/theme';
import { AuthProvider } from './lib/auth';
import { AppLayout } from './components/layout/AppLayout';
import { PublicLayout } from './components/layout/PublicLayout';
import { ProtectedRoute } from './components/layout/ProtectedRoute';
import { LandingPage } from './pages/LandingPage';
import { Styleguide } from './pages/Styleguide';

/** Generic placeholder component rendering the section title per Prompt 24 rules. */
function PagePlaceholder({ title, description }: { title: string; description?: string }): React.ReactElement {
  return (
    <div className="bg-paper border border-line rounded-2xl p-8 shadow-soft">
      <h1 className="text-3xl font-serif text-espresso mb-2">{title}</h1>
      <p className="text-moss-soft text-sm font-sans">
        {description || `Placeholder frame for ${title}. Implementation arrives in upcoming prompts.`}
      </p>
    </div>
  );
}

/** Shared report placeholder extracting token parameter. */
function SharedReportPlaceholder(): React.ReactElement {
  const { token } = useParams<{ token: string }>();
  return (
    <div className="max-w-content mx-auto p-8">
      <div className="bg-paper border border-line rounded-2xl p-8 shadow-soft">
        <h1 className="text-3xl font-serif text-espresso mb-2">Shared Report</h1>
        <p className="text-moss-soft text-sm font-sans mb-4">
          Viewing read-only report token:{' '}
          <span className="font-mono bg-oat px-2 py-0.5 rounded text-moss-ink">{token}</span>
        </p>
      </div>
    </div>
  );
}

/** 404 Not Found component. */
function NotFoundPage(): React.ReactElement {
  return (
    <div className="flex flex-col items-center justify-center min-h-[60vh] p-8 text-center">
      <h1 className="text-4xl font-serif text-espresso mb-2">404 Not Found</h1>
      <p className="text-moss-soft text-sm font-sans max-w-sm mb-6">
        The requested page does not exist or has been moved.
      </p>
    </div>
  );
}

/** Root application component wiring the routing structure. */
export function App(): React.ReactElement {
  return (
    <ThemeProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            {/* Public Layout Routes */}
            <Route element={<PublicLayout />}>
              <Route path="/" element={<LandingPage />} />
              <Route path="/login" element={<PagePlaceholder title="Login" description="Sign in to your QueryMind account." />} />
              <Route path="/signup" element={<PagePlaceholder title="Sign Up" description="Create a new QueryMind workspace." />} />
              <Route path="/r/:token" element={<SharedReportPlaceholder />} />
              <Route path="/styleguide" element={<Styleguide />} />
            </Route>

            {/* Authenticated App Layout Routes */}
            <Route
              path="/app"
              element={
                <ProtectedRoute>
                  <AppLayout />
                </ProtectedRoute>
              }
            >
              <Route index element={<PagePlaceholder title="Chat Workspace" description="Natural language querying and analytical synthesis." />} />
              <Route path="history" element={<PagePlaceholder title="History" description="Review past queries and execution traces." />} />
              <Route path="saved" element={<PagePlaceholder title="Saved Questions" description="Quick access to pinned and recurring queries." />} />
              <Route path="sources" element={<PagePlaceholder title="Data Sources" description="Manage connected PostgreSQL databases and schemas." />} />
              <Route path="evals" element={<PagePlaceholder title="Evals" description="Deterministic benchmarks and accuracy evaluations." />} />
              <Route path="ops" element={<PagePlaceholder title="Ops" description="Operational health, cache hit rates, and latency traces." />} />
              <Route path="settings" element={<PagePlaceholder title="Settings" description="Workspace configuration and preferences." />} />

              {/* Admin Protected Route: Strict admin-only access */}
              <Route
                path="admin/users"
                element={
                  <ProtectedRoute allowedRoles={['admin']}>
                    <PagePlaceholder title="Admin Users" description="Manage organization members, credentials, and access roles." />
                  </ProtectedRoute>
                }
              />
            </Route>

            {/* Catch-All 404 Route */}
            <Route element={<PublicLayout />}>
              <Route path="*" element={<NotFoundPage />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ThemeProvider>
  );
}

export default App;
