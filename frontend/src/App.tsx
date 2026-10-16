import React from 'react';
import { BrowserRouter, Routes, Route, useParams } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ThemeProvider } from './lib/theme';
import { AuthProvider } from './lib/auth';
import { AppLayout } from './components/layout/AppLayout';
import { PublicLayout } from './components/layout/PublicLayout';
import { ProtectedRoute } from './components/layout/ProtectedRoute';
import { LandingPage } from './pages/LandingPage';
import { Styleguide } from './pages/Styleguide';
import { Login } from './pages/Login';
import { Signup } from './pages/Signup';
import { Chat } from './pages/app/Chat';
import { History } from './pages/app/History';
import { Saved } from './pages/app/Saved';
import { Sources } from './pages/app/Sources';
import { Evals } from './pages/app/Evals';
import { Ops } from './pages/app/Ops';
import { Users } from './pages/app/admin/Users';
import { DevResults } from './pages/app/DevResults';
import { Settings } from './pages/app/Settings';
import { NotFound } from './pages/NotFound';
import { ErrorBoundary, ToastProvider } from './components/feedback';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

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
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <ThemeProvider>
          <AuthProvider>
            <ToastProvider>
              <BrowserRouter>
                <Routes>
                  {/* Public Layout Routes */}
                  <Route element={<PublicLayout />}>
                    <Route path="/" element={<LandingPage />} />
                    <Route path="/login" element={<Login />} />
                    <Route path="/signup" element={<Signup />} />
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
                    <Route index element={<Chat />} />
                    <Route path="history" element={<History />} />
                    <Route path="saved" element={<Saved />} />
                    <Route path="sources" element={<Sources />} />
                    <Route path="evals" element={<Evals />} />
                    <Route
                      path="ops"
                      element={
                        <ProtectedRoute allowedRoles={['admin']}>
                          <Ops />
                        </ProtectedRoute>
                      }
                    />
                    <Route path="settings" element={<Settings />} />
                    <Route path="dev/results" element={<DevResults />} />

                    {/* Admin Protected Route: Strict admin-only access */}
                    <Route
                      path="admin/users"
                      element={
                        <ProtectedRoute allowedRoles={['admin']}>
                          <Users />
                        </ProtectedRoute>
                      }
                    />
                  </Route>

                  {/* Catch-All 404 Route */}
                  <Route path="*" element={<NotFound />} />
                </Routes>
              </BrowserRouter>
            </ToastProvider>
          </AuthProvider>
        </ThemeProvider>
      </QueryClientProvider>
    </ErrorBoundary>
  );
}

export default App;
