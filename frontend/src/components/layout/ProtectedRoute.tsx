import React from 'react';
import { Navigate, useLocation, Link } from 'react-router-dom';
import { useAuth, type UserRole } from '../../lib/auth';

export interface ProtectedRouteProps {
  children?: React.ReactNode;
  allowedRoles?: UserRole[];
}

/**
 * Route guard enforcing authentication and role-based access control.
 *
 * If unauthenticated: redirects to /login.
 * If user lacks required role (e.g., viewer accessing admin page):
 * displays an explicit 403 Forbidden screen with role explanation.
 */
export function ProtectedRoute({
  children,
  allowedRoles,
}: ProtectedRouteProps): React.ReactElement {
  const { user, isAuthenticated } = useAuth();
  const location = useLocation();

  if (!isAuthenticated || !user) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  // Check role authorization
  if (allowedRoles && allowedRoles.length > 0 && !allowedRoles.includes(user.role)) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] p-8 text-center">
        <div className="w-12 h-12 rounded-full bg-rose/20 text-danger flex items-center justify-center font-bold text-xl mb-4 border border-rose">
          !
        </div>
        <h1 className="text-3xl font-serif text-espresso mb-2">Access Denied (403)</h1>
        <p className="text-moss-soft max-w-md mb-6 font-sans text-sm leading-relaxed">
          Your current role (<span className="font-mono font-semibold text-moss-ink">{user.role}</span>) does not
          have permission to view this page. This section is restricted to{' '}
          <span className="font-mono font-semibold text-moss-ink">{allowedRoles.join(', ')}</span>.
        </p>
        <Link
          to="/app"
          className="inline-flex items-center justify-center px-5 py-2.5 rounded-full bg-moss-ink text-oat font-sans text-sm font-medium hover:opacity-90 transition-opacity"
        >
          Return to Workspace
        </Link>
      </div>
    );
  }

  return <>{children}</>;
}

export default ProtectedRoute;
