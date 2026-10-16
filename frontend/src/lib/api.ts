/**
 * Typed API fetch client with in-memory JWT authentication and structured error handling.
 *
 * Rules:
 * - Attaches JWT strictly from in-memory auth context.
 * - Never stores tokens in localStorage or cookies.
 * - Handles 401 by redirecting to /login.
 * - Parses shared error shape { code, message, hint }.
 */

export interface ApiErrorShape {
  code: string;
  message: string;
  hint?: string;
}

export class ApiError extends Error {
  code: string;
  hint?: string;
  status: number;

  constructor(error: ApiErrorShape, status: number) {
    super(error.message);
    this.name = 'ApiError';
    this.code = error.code;
    this.hint = error.hint;
    this.status = status;
  }
}

// In-memory token getter registration
let inMemoryTokenGetter: (() => string | null) | null = null;
let onUnauthorizedHandler: (() => void) | null = null;

export function registerTokenGetter(getter: () => string | null): void {
  inMemoryTokenGetter = getter;
}

export function registerUnauthorizedHandler(handler: () => void): void {
  onUnauthorizedHandler = handler;
}

export async function apiFetch<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const headers = new Headers(options.headers || {});

  // Attach in-memory JWT token if available
  const token = inMemoryTokenGetter ? inMemoryTokenGetter() : null;
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  // Default Content-Type to JSON if sending a body
  if (options.body && typeof options.body === 'string' && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const response = await fetch(endpoint, {
    ...options,
    headers,
  });

  // Handle 401 Unauthorized
  if (response.status === 401) {
    if (onUnauthorizedHandler) {
      onUnauthorizedHandler();
    } else if (typeof window !== 'undefined' && window.location.pathname !== '/login') {
      window.location.href = '/login';
    }
    throw new ApiError(
      {
        code: 'UNAUTHORIZED',
        message: 'Your session has expired or is invalid. Please log in again.',
        hint: 'Enter your credentials on the login page.',
      },
      401
    );
  }

  // Parse response
  if (!response.ok) {
    let errorShape: ApiErrorShape;
    try {
      const data = await response.json();
      if (data && typeof data === 'object') {
        const detail = data.detail || data;
        errorShape = {
          code: detail.code || 'REQUEST_FAILED',
          message: detail.message || (typeof detail === 'string' ? detail : 'An unexpected error occurred.'),
          hint: detail.hint,
        };
      } else {
        errorShape = {
          code: 'REQUEST_FAILED',
          message: response.statusText || 'Request failed.',
        };
      }
    } catch {
      errorShape = {
        code: 'NETWORK_ERROR',
        message: `HTTP ${response.status}: ${response.statusText}`,
      };
    }
    throw new ApiError(errorShape, response.status);
  }

  // Return parsed JSON or empty object
  if (response.status === 204) {
    return {} as T;
  }
  return response.json() as Promise<T>;
}

export function apiGet<T>(endpoint: string, options?: RequestInit): Promise<T> {
  return apiFetch<T>(endpoint, { ...options, method: 'GET' });
}

export function apiPost<T>(endpoint: string, body?: any, options?: RequestInit): Promise<T> {
  return apiFetch<T>(endpoint, {
    ...options,
    method: 'POST',
    body: body ? JSON.stringify(body) : undefined,
  });
}

export function apiPut<T>(endpoint: string, body?: any, options?: RequestInit): Promise<T> {
  return apiFetch<T>(endpoint, {
    ...options,
    method: 'PUT',
    body: body ? JSON.stringify(body) : undefined,
  });
}

export function apiPatch<T>(endpoint: string, body?: any, options?: RequestInit): Promise<T> {
  return apiFetch<T>(endpoint, {
    ...options,
    method: 'PATCH',
    body: body ? JSON.stringify(body) : undefined,
  });
}

export function apiDelete<T>(endpoint: string, options?: RequestInit): Promise<T> {
  return apiFetch<T>(endpoint, { ...options, method: 'DELETE' });
}
