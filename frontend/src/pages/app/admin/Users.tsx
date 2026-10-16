import React, { useState, useEffect } from 'react';
import { Navigate } from 'react-router-dom';
import { useAuth, type UserRole } from '../../../lib/auth';
import {
  type AdminUser,
  ADMIN_USERS_STORAGE_KEY,
  DEFAULT_ADMIN_USERS,
  ServerEnforcedBanner,
  UserTable,
  PermissionsMatrix,
  RolePreview,
} from '../../../components/admin';
import { Button } from '../../../components/ui/Button';

/**
 * Admin User Management and RBAC Configuration Page (/app/admin/users).
 *
 * Implements:
 * 1. Rose header panel and user accounts table (email, role badge, created, last active).
 * 2. Role switching select with confirm modal, guarding last admin demotion.
 * 3. Role permissions matrix across tables (Full, Partial with column list popover, None).
 * 4. Interactive role preview simulator testing queries as admin, analyst, or viewer.
 * 5. Server-enforced architecture banner clarifying database-level RBAC rules.
 *
 * Acceptance:
 * - Non-admin users are immediately redirected to /app.
 * - Role changes persist in browser storage across page reloads.
 */
export const Users: React.FC = () => {
  const { user, setRole } = useAuth();
  const [showPreview, setShowPreview] = useState<boolean>(false);
  const [previewRole, setPreviewRole] = useState<UserRole>('viewer');

  // Load user records from localStorage or seed initial default users
  const [users, setUsers] = useState<AdminUser[]>(() => {
    try {
      const stored = localStorage.getItem(ADMIN_USERS_STORAGE_KEY);
      if (stored) {
        const parsed = JSON.parse(stored);
        if (Array.isArray(parsed) && parsed.length > 0) {
          return parsed;
        }
      }
    } catch {
      // Fallback on parse failure
    }
    return DEFAULT_ADMIN_USERS;
  });

  // Keep localStorage synchronized whenever users state changes
  useEffect(() => {
    try {
      localStorage.setItem(ADMIN_USERS_STORAGE_KEY, JSON.stringify(users));
    } catch {
      // LocalStorage error handling
    }
  }, [users]);

  // WHY: Non-admin users must be redirected away from administrative routes
  if (!user || user.role !== 'admin') {
    return <Navigate to="/app" replace />;
  }

  const handleRoleChanged = (userId: number, newRole: UserRole) => {
    setUsers((prev) => {
      const updated = prev.map((u) => (u.id === userId ? { ...u, role: newRole } : u));
      try {
        localStorage.setItem(ADMIN_USERS_STORAGE_KEY, JSON.stringify(updated));
      } catch {
        // Storage write error handling
      }
      return updated;
    });

    // Synchronize active session if admin modifies their own role
    const changed = users.find((u) => u.id === userId);
    if (changed && changed.email === user.email) {
      setRole(newRole);
    }
  };

  const handleOpenPreview = (role: UserRole = 'viewer') => {
    setPreviewRole(role);
    setShowPreview(true);
  };

  const adminCount = users.filter((u) => u.role === 'admin').length;
  const analystCount = users.filter((u) => u.role === 'analyst').length;
  const viewerCount = users.filter((u) => u.role === 'viewer').length;

  return (
    <div className="space-y-8 max-w-7xl mx-auto pb-16">
      {/* 1. Rose Header Panel */}
      <section className="bg-rose/30 dark:bg-rose/15 border border-rose-deep/20 rounded-3xl p-6 sm:p-8 flex flex-col md:flex-row md:items-center justify-between gap-6 shadow-soft">
        <div className="space-y-2">
          <div className="flex items-center gap-2">
            <span className="w-2.5 h-2.5 rounded-full bg-danger animate-pulse" />
            <span className="text-xs font-mono uppercase tracking-wider text-danger font-semibold">
              Organization & Access Control
            </span>
          </div>
          <h1 className="font-heading text-3xl sm:text-4xl text-moss-ink tracking-tight">
            User Management & Permissions
          </h1>
          <p className="text-xs sm:text-sm font-sans text-moss-soft max-w-xl leading-relaxed">
            Configure member roles, inspect database permissions matrices, and preview query boundaries.
            Access policies are compiled to database grants and enforced at runtime.
          </p>

          {/* User count chips */}
          <div className="flex flex-wrap items-center gap-2 pt-2">
            <span className="text-xs font-sans px-2.5 py-1 rounded-full bg-paper/80 border border-line text-moss-ink">
              Total Users: <strong className="font-mono">{users.length}</strong>
            </span>
            <span className="text-xs font-sans px-2.5 py-1 rounded-full bg-rose/40 text-danger border border-rose font-medium">
              Admins: <strong className="font-mono">{adminCount}</strong>
            </span>
            <span className="text-xs font-sans px-2.5 py-1 rounded-full bg-lilac/40 text-lilac-deep border border-lilac font-medium">
              Analysts: <strong className="font-mono">{analystCount}</strong>
            </span>
            <span className="text-xs font-sans px-2.5 py-1 rounded-full bg-oat border border-line text-moss-soft font-medium">
              Viewers: <strong className="font-mono">{viewerCount}</strong>
            </span>
          </div>
        </div>

        {/* Action Button: Preview as role */}
        <div className="flex-shrink-0 flex items-center gap-3">
          <Button
            variant="flare"
            size="md"
            onClick={() => handleOpenPreview('viewer')}
            className="flex items-center gap-2"
          >
            <span>Preview as Role</span>
            <span>👁</span>
          </Button>
        </div>
      </section>

      {/* 5. Server Enforced Banner */}
      <ServerEnforcedBanner />

      {/* 1 & 2. Table of Users */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="font-heading text-xl text-moss-ink">Workspace Members</h2>
            <p className="text-xs font-sans text-moss-soft">
              Select any user to update their role assignment. Changes persist across sessions.
            </p>
          </div>
        </div>
        <UserTable
          users={users}
          currentAdminEmail={user.email}
          onRoleChanged={handleRoleChanged}
        />
      </section>

      {/* 4. Role Preview Sandbox (Toggleable / In-place) */}
      {showPreview && (
        <section id="role-preview-section" className="scroll-mt-6">
          <RolePreview
            initialRole={previewRole}
            onClose={() => setShowPreview(false)}
          />
        </section>
      )}

      {/* 3. Role Permissions Matrix */}
      <section className="space-y-3">
        <PermissionsMatrix onPreviewRole={handleOpenPreview} />
      </section>
    </div>
  );
};

export default Users;
