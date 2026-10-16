import React from 'react';

/**
 * Banner explaining that data restrictions are enforced strictly at the database
 * and server middleware level rather than through AI prompt instructions.
 */
export function ServerEnforcedBanner(): React.ReactElement {
  return (
    <div
      role="region"
      aria-label="Security Architecture Banner"
      className="bg-paper border border-line rounded-card p-4 sm:p-5 shadow-soft flex items-start gap-4 transition-all"
    >
      <div className="w-10 h-10 rounded-full bg-rose/20 text-danger flex items-center justify-center flex-shrink-0 border border-rose font-bold text-lg">
        <svg
          className="w-5 h-5 text-danger"
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
          xmlns="http://www.w3.org/2000/svg"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={2}
            d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z"
          />
        </svg>
      </div>

      <div className="space-y-1">
        <div className="flex items-center gap-2">
          <span className="text-xs font-mono font-semibold uppercase tracking-wider text-danger bg-rose/40 px-2 py-0.5 rounded">
            Server-Enforced RBAC
          </span>
          <span className="text-xs font-sans text-moss-soft">PostgreSQL Role Grants & AST Validation</span>
        </div>
        <h3 className="font-heading text-lg text-moss-ink">
          Security Boundaries Are Enforced by the Server, Not the AI
        </h3>
        <p className="text-sm font-sans text-moss-soft leading-relaxed max-w-4xl">
          Role-based restrictions, column exclusions, and sensitive PII guards are hard-enforced in code
          and database permissions before any query reaches the database. Even if prompt injection attempts
          occur or an AI model is instructed to disclose restricted data, the server rejects unauthorized requests
          with HTTP 403 Forbidden.
        </p>
      </div>
    </div>
  );
}

export default ServerEnforcedBanner;
