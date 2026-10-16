import React, { createContext, useContext, useEffect, useState } from 'react';
import { registerTokenGetter, registerUnauthorizedHandler } from './api';

export type UserRole = 'viewer' | 'analyst' | 'admin';

export interface User {
  id: number;
  email: string;
  role: UserRole;
}

export interface AuthContextType {
  user: User | null;
  token: string | null;
  isAuthenticated: boolean;
  login: (token: string, user: User) => void;
  logout: () => void;
  setRole: (role: UserRole) => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export interface AuthProviderProps {
  children: React.ReactNode;
  initialUser?: User | null;
  initialToken?: string | null;
}

/**
 * In-memory Authentication Provider.
 *
 * CRITICAL RULE:
 * Tokens and session states exist strictly in React memory (useState).
 * NEVER store tokens in localStorage, sessionStorage, or cookies.
 */
export function AuthProvider({
  children,
  // Default to a signed-in analyst user in development for instant workflow access
  initialUser = { id: 1, email: 'analyst@querymind.local', role: 'analyst' },
  initialToken = 'mock-in-memory-jwt-token',
}: AuthProviderProps): React.ReactElement {
  const [user, setUser] = useState<User | null>(initialUser);
  const [token, setToken] = useState<string | null>(initialToken);

  // Synchronize token getter with apiFetch client
  useEffect(() => {
    registerTokenGetter(() => token);
  }, [token]);

  // Handle unauthorized response callback
  useEffect(() => {
    registerUnauthorizedHandler(() => {
      setUser(null);
      setToken(null);
    });
  }, []);

  const login = (newToken: string, newUser: User): void => {
    setToken(newToken);
    setUser(newUser);
  };

  const logout = (): void => {
    setToken(null);
    setUser(null);
  };

  const setRole = (role: UserRole): void => {
    if (user) {
      setUser({ ...user, role });
    } else {
      setUser({ id: 99, email: 'user@querymind.local', role });
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isAuthenticated: !!user && !!token,
        login,
        logout,
        setRole,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

/** Access the active in-memory authentication context. */
export function useAuth(): AuthContextType {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}
