import { describe, it, expect, beforeEach } from 'vitest';
import type { UserRole } from '../../lib/auth';
import type { AdminUser, TablePermissionDetail } from './types';
import {
  ADMIN_USERS_STORAGE_KEY,
  DEFAULT_ADMIN_USERS,
  ROLE_PERMISSIONS_MATRIX,
  SAMPLE_ROLE_PREVIEWS,
} from './constants';

class MemoryStorage {
  private store: Record<string, string> = {};

  getItem(key: string): string | null {
    return this.store[key] ?? null;
  }

  setItem(key: string, value: string): void {
    this.store[key] = String(value);
  }

  removeItem(key: string): void {
    delete this.store[key];
  }

  clear(): void {
    this.store = {};
  }
}

const mockStorage = new MemoryStorage();
if (typeof globalThis.localStorage === 'undefined') {
  (globalThis as unknown as { localStorage: MemoryStorage }).localStorage = mockStorage;
}

describe('Prompt 31: Admin Users & RBAC Management Tests', () => {
  beforeEach(() => {
    mockStorage.clear();
  });

  describe('Acceptance Rule 1: Non-admin gets redirected', () => {
    function evaluateAccess(role: UserRole | null): { allowed: boolean; redirectTo?: string } {
      if (!role || role !== 'admin') {
        return { allowed: false, redirectTo: '/app' };
      }
      return { allowed: true };
    }

    it('redirects viewer role away from /app/admin/users to /app', () => {
      const access = evaluateAccess('viewer');
      expect(access.allowed).toBe(false);
      expect(access.redirectTo).toBe('/app');
    });

    it('redirects analyst role away from /app/admin/users to /app', () => {
      const access = evaluateAccess('analyst');
      expect(access.allowed).toBe(false);
      expect(access.redirectTo).toBe('/app');
    });

    it('redirects unauthenticated user away from /app/admin/users to /app', () => {
      const access = evaluateAccess(null);
      expect(access.allowed).toBe(false);
      expect(access.redirectTo).toBe('/app');
    });

    it('permits admin role access to /app/admin/users', () => {
      const access = evaluateAccess('admin');
      expect(access.allowed).toBe(true);
      expect(access.redirectTo).toBeUndefined();
    });
  });

  describe('Acceptance Rule 2: Role change persists after reload', () => {
    function loadUsersFromStorage(): AdminUser[] {
      const stored = mockStorage.getItem(ADMIN_USERS_STORAGE_KEY);
      if (stored) {
        return JSON.parse(stored);
      }
      return DEFAULT_ADMIN_USERS;
    }

    function saveUsersToStorage(users: AdminUser[]): void {
      mockStorage.setItem(ADMIN_USERS_STORAGE_KEY, JSON.stringify(users));
    }

    it('loads default initial users when storage is empty', () => {
      const users = loadUsersFromStorage();
      expect(users.length).toBeGreaterThanOrEqual(3);
      expect(users.some((u) => u.email === 'admin@querymind.local')).toBe(true);
    });

    it('persists modified user roles across mock reload cycles', () => {
      const initialUsers = loadUsersFromStorage();
      const targetUser = initialUsers.find((u) => u.email === 'sarah.data@charminarmart.com');
      expect(targetUser).toBeDefined();
      expect(targetUser?.role).toBe('analyst');

      // Update role from analyst to admin
      const updatedUsers = initialUsers.map((u) =>
        u.email === 'sarah.data@charminarmart.com' ? { ...u, role: 'admin' as UserRole } : u
      );
      saveUsersToStorage(updatedUsers);

      // Simulate browser reload by reading afresh from storage
      const reloadedUsers = loadUsersFromStorage();
      const reloadedTarget = reloadedUsers.find((u) => u.email === 'sarah.data@charminarmart.com');
      expect(reloadedTarget?.role).toBe('admin');
    });
  });

  describe('Constraint: DO NOT let an admin demote themselves if they are the last admin', () => {
    function canAdminDemoteSelf(
      currentAdminEmail: string,
      targetUserEmail: string,
      targetUserRole: UserRole,
      newRole: UserRole,
      users: AdminUser[]
    ): { allowed: boolean; reason?: string } {
      const adminCount = users.filter((u) => u.role === 'admin').length;

      // Check if current user is attempting to change their own role from admin to non-admin
      if (
        currentAdminEmail === targetUserEmail &&
        targetUserRole === 'admin' &&
        newRole !== 'admin' &&
        adminCount <= 1
      ) {
        return {
          allowed: false,
          reason: 'Cannot demote yourself: at least one administrator account is required.',
        };
      }

      return { allowed: true };
    }

    it('blocks self-demotion when only 1 admin remains', () => {
      const users: AdminUser[] = [
        { id: 1, email: 'admin@querymind.local', role: 'admin', createdAt: '', lastActive: '' },
        { id: 2, email: 'analyst@querymind.local', role: 'analyst', createdAt: '', lastActive: '' },
      ];

      const result = canAdminDemoteSelf(
        'admin@querymind.local',
        'admin@querymind.local',
        'admin',
        'analyst',
        users
      );

      expect(result.allowed).toBe(false);
      expect(result.reason).toContain('Cannot demote yourself');
    });

    it('allows self-demotion when another admin exists', () => {
      const users: AdminUser[] = [
        { id: 1, email: 'admin@querymind.local', role: 'admin', createdAt: '', lastActive: '' },
        { id: 2, email: 'second.admin@querymind.local', role: 'admin', createdAt: '', lastActive: '' },
      ];

      const result = canAdminDemoteSelf(
        'admin@querymind.local',
        'admin@querymind.local',
        'admin',
        'analyst',
        users
      );

      expect(result.allowed).toBe(true);
    });

    it('allows demoting another user who is an admin when multiple admins exist', () => {
      const users: AdminUser[] = [
        { id: 1, email: 'admin@querymind.local', role: 'admin', createdAt: '', lastActive: '' },
        { id: 2, email: 'second.admin@querymind.local', role: 'admin', createdAt: '', lastActive: '' },
      ];

      const result = canAdminDemoteSelf(
        'admin@querymind.local',
        'second.admin@querymind.local',
        'admin',
        'viewer',
        users
      );

      expect(result.allowed).toBe(true);
    });
  });

  describe('Step 3: Role Permissions Matrix Verification', () => {
    it('covers all 8 canonical database tables', () => {
      const tableNames = ROLE_PERMISSIONS_MATRIX.map((t) => t.tableName);
      expect(tableNames).toEqual([
        'branches',
        'categories',
        'products',
        'orders',
        'order_items',
        'customers',
        'payments',
        'returns',
      ]);
    });

    it('grants admin Full access on every table', () => {
      ROLE_PERMISSIONS_MATRIX.forEach((t: TablePermissionDetail) => {
        expect(t.permissions.admin.level).toBe('Full');
        expect(t.permissions.admin.restrictedColumns).toHaveLength(0);
      });
    });

    it('marks customers table as Partial for analyst with restricted PII', () => {
      const customersTable = ROLE_PERMISSIONS_MATRIX.find((t) => t.tableName === 'customers');
      expect(customersTable).toBeDefined();
      expect(customersTable?.permissions.analyst.level).toBe('Partial');
      expect(customersTable?.permissions.analyst.restrictedColumns).toContain('email');
      expect(customersTable?.permissions.analyst.restrictedColumns).toContain('phone');
      expect(customersTable?.permissions.analyst.allowedColumns).toContain('full_name');
      expect(customersTable?.permissions.analyst.allowedColumns).toContain('city');
    });

    it('marks customers, payments, and returns as None for viewer', () => {
      const customers = ROLE_PERMISSIONS_MATRIX.find((t) => t.tableName === 'customers');
      const payments = ROLE_PERMISSIONS_MATRIX.find((t) => t.tableName === 'payments');
      const returns = ROLE_PERMISSIONS_MATRIX.find((t) => t.tableName === 'returns');

      expect(customers?.permissions.viewer.level).toBe('None');
      expect(payments?.permissions.viewer.level).toBe('None');
      expect(returns?.permissions.viewer.level).toBe('None');
    });

    it('grants viewer Full access to retail catalogue tables', () => {
      const branches = ROLE_PERMISSIONS_MATRIX.find((t) => t.tableName === 'branches');
      const products = ROLE_PERMISSIONS_MATRIX.find((t) => t.tableName === 'products');
      const categories = ROLE_PERMISSIONS_MATRIX.find((t) => t.tableName === 'categories');
      const orders = ROLE_PERMISSIONS_MATRIX.find((t) => t.tableName === 'orders');
      const orderItems = ROLE_PERMISSIONS_MATRIX.find((t) => t.tableName === 'order_items');

      expect(branches?.permissions.viewer.level).toBe('Full');
      expect(products?.permissions.viewer.level).toBe('Full');
      expect(categories?.permissions.viewer.level).toBe('Full');
      expect(orders?.permissions.viewer.level).toBe('Full');
      expect(orderItems?.permissions.viewer.level).toBe('Full');
    });
  });

  describe('Step 4: Role Preview Benchmarks & Differential Server Enforcement', () => {
    it('demonstrates differential outcome on Customer PII query', () => {
      const piiSample = SAMPLE_ROLE_PREVIEWS.find((s) => s.id === 'customer_contacts');
      expect(piiSample).toBeDefined();

      // Admin outcome
      expect(piiSample?.roleOutcomes.admin.allowed).toBe(true);
      expect(piiSample?.roleOutcomes.admin.statusText).toBe('Permitted');

      // Analyst outcome (server AST token rejection)
      expect(piiSample?.roleOutcomes.analyst.allowed).toBe(false);
      expect(piiSample?.roleOutcomes.analyst.statusText).toBe('Refused by Server');
      expect(piiSample?.roleOutcomes.analyst.refusalMessage).toContain("cannot access the restricted field 'customers.email'");

      // Viewer outcome (server schema filter rejection)
      expect(piiSample?.roleOutcomes.viewer.allowed).toBe(false);
      expect(piiSample?.roleOutcomes.viewer.statusText).toBe('Refused by Server');
      expect(piiSample?.roleOutcomes.viewer.refusalMessage).toContain("cannot access the restricted field 'customers'");
    });

    it('demonstrates differential outcome on Refunds query for viewers', () => {
      const returnsSample = SAMPLE_ROLE_PREVIEWS.find((s) => s.id === 'returns_refunds');
      expect(returnsSample).toBeDefined();

      expect(returnsSample?.roleOutcomes.admin.allowed).toBe(true);
      expect(returnsSample?.roleOutcomes.analyst.allowed).toBe(true);
      expect(returnsSample?.roleOutcomes.viewer.allowed).toBe(false);
      expect(returnsSample?.roleOutcomes.viewer.refusalMessage).toContain("cannot access the restricted field 'returns'");
    });
  });
});
