import React from 'react';
import { Button } from '../components/ui/Button';

export interface ErrorPageProps {
  error?: Error | null;
  onReset?: () => void;
}

/**
 * Global application error boundary page.
 * Displays error context and an ink 'Try again' recovery action.
 */
export function ErrorPage({ error, onReset }: ErrorPageProps): React.ReactElement {
  const handleTryAgain = () => {
    if (onReset) {
      onReset();
    } else {
      window.location.reload();
    }
  };

  return (
    <div className="min-h-screen bg-oat flex items-center justify-center p-6 text-center">
      <div className="w-full max-w-md bg-paper border border-line rounded-card p-8 sm:p-10 shadow-soft space-y-6">
        {/* Warning Icon Badge */}
        <div className="mx-auto w-14 h-14 rounded-full bg-rose/30 border border-danger/30 flex items-center justify-center text-danger text-2xl font-bold">
          !
        </div>

        <div className="space-y-2">
          <h1 className="font-heading text-3xl sm:text-4xl text-espresso tracking-tight">
            Something went wrong
          </h1>
          <p className="font-sans text-sm text-moss-soft leading-relaxed">
            An unexpected application error occurred while processing this request.
          </p>
        </div>

        {error?.message && (
          <div className="p-3.5 rounded-input bg-rose/15 border border-danger/20 text-left font-mono text-xs text-danger overflow-x-auto max-h-32">
            <span className="font-bold block mb-1 uppercase tracking-wider text-[10px]">
              Error Details:
            </span>
            {error.message}
          </div>
        )}

        <div className="flex flex-col sm:flex-row items-center justify-center gap-3 pt-2">
          <Button variant="ink" size="md" fullWidth onClick={handleTryAgain}>
            Try again
          </Button>
          <a
            href="/app"
            className="w-full inline-flex items-center justify-center font-sans font-medium rounded-input transition-all duration-fast py-2 text-base border border-line bg-paper text-moss-ink hover:bg-oat"
          >
            Return to Workspace
          </a>
        </div>
      </div>
    </div>
  );
}

export default ErrorPage;
