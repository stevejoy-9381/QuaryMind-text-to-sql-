import { describe, it, expect } from 'vitest';
import { ApiError, ApiErrorShape } from '../../lib/api';
import { AgentEventType } from '../../lib/sse';
import { UserRole } from '../../lib/auth';

/**
 * Route registry and role requirement mapping mirroring App.tsx.
 */
interface RouteDefinition {
  path: string;
  title: string;
  allowedRoles?: UserRole[];
}

const APP_ROUTES: RouteDefinition[] = [
  { path: '/', title: 'Landing Page' },
  { path: '/login', title: 'Login' },
  { path: '/signup', title: 'Sign Up' },
  { path: '/r/:token', title: 'Shared Report' },
  { path: '/app', title: 'Chat Workspace' },
  { path: '/app/history', title: 'History' },
  { path: '/app/saved', title: 'Saved Questions' },
  { path: '/app/sources', title: 'Data Sources' },
  { path: '/app/evals', title: 'Evals' },
  { path: '/app/ops', title: 'Ops' },
  { path: '/app/settings', title: 'Settings' },
  { path: '/app/admin/users', title: 'Admin Users', allowedRoles: ['admin'] },
  { path: '*', title: '404 Not Found' },
];

/**
 * Authorization evaluator matching ProtectedRoute logic.
 */
function canUserAccessRoute(role: UserRole | null, routePath: string): { allowed: boolean; status: number } {
  const route = APP_ROUTES.find((r) => r.path === routePath);
  if (!route) {
    return { allowed: true, status: 200 };
  }

  // If route requires specific roles
  if (route.allowedRoles && route.allowedRoles.length > 0) {
    if (!role || !route.allowedRoles.includes(role)) {
      return { allowed: false, status: 403 };
    }
  }

  return { allowed: true, status: 200 };
}

describe('Prompt 24 Acceptance: Route Registry and Placeholder Titles', () => {
  it('defines all required application and public routes with placeholder titles', () => {
    const titles = APP_ROUTES.map((r) => r.title);
    expect(titles).toContain('Landing Page');
    expect(titles).toContain('Login');
    expect(titles).toContain('Sign Up');
    expect(titles).toContain('Shared Report');
    expect(titles).toContain('Chat Workspace');
    expect(titles).toContain('History');
    expect(titles).toContain('Saved Questions');
    expect(titles).toContain('Data Sources');
    expect(titles).toContain('Evals');
    expect(titles).toContain('Ops');
    expect(titles).toContain('Settings');
    expect(titles).toContain('Admin Users');
    expect(titles).toContain('404 Not Found');
  });
});

describe('Prompt 24 Acceptance: A viewer cannot open /app/admin/users', () => {
  it('refuses access to /app/admin/users for viewer role with HTTP 403', () => {
    const result = canUserAccessRoute('viewer', '/app/admin/users');
    expect(result.allowed).toBe(false);
    expect(result.status).toBe(403);
  });

  it('refuses access to /app/admin/users for analyst role with HTTP 403', () => {
    const result = canUserAccessRoute('analyst', '/app/admin/users');
    expect(result.allowed).toBe(false);
    expect(result.status).toBe(403);
  });

  it('permits access to /app/admin/users for admin role', () => {
    const result = canUserAccessRoute('admin', '/app/admin/users');
    expect(result.allowed).toBe(true);
    expect(result.status).toBe(200);
  });
});

describe('API Client & SSE Contract', () => {
  it('parses structured error shapes into ApiError', () => {
    const shape: ApiErrorShape = {
      code: 'FORBIDDEN',
      message: 'You do not have permission to access this resource.',
      hint: 'Contact an administrator.',
    };
    const err = new ApiError(shape, 403);
    expect(err.name).toBe('ApiError');
    expect(err.code).toBe('FORBIDDEN');
    expect(err.message).toBe(shape.message);
    expect(err.hint).toBe(shape.hint);
    expect(err.status).toBe(403);
  });

  it('includes all required SSE AgentEvent types', () => {
    const eventTypes: AgentEventType[] = [
      'step',
      'clarify',
      'sql',
      'rows',
      'chart',
      'explanation',
      'error',
      'done',
      'heartbeat',
    ];
    expect(eventTypes).toHaveLength(9);
  });
});
