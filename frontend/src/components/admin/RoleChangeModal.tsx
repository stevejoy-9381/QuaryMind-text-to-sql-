import React from 'react';
import type { UserRole } from '../../lib/auth';
import type { AdminUser } from './types';
import { Modal } from '../ui/Modal';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';

export interface RoleChangeModalProps {
  isOpen: boolean;
  user: AdminUser | null;
  targetRole: UserRole | null;
  isLastAdminDemotion: boolean;
  onClose: () => void;
  onConfirm: () => void;
}

/** Get badge variant for role string. */
function getRoleBadgeVariant(role: UserRole): 'danger' | 'info' | 'neutral' {
  if (role === 'admin') return 'danger';
  if (role === 'analyst') return 'info';
  return 'neutral';
}

/**
 * Confirmation dialog for modifying a user's role assignment.
 * Enforces the safety invariant: prevents the last admin from demoting themselves.
 */
export function RoleChangeModal({
  isOpen,
  user,
  targetRole,
  isLastAdminDemotion,
  onClose,
  onConfirm,
}: RoleChangeModalProps): React.ReactElement | null {
  if (!user || !targetRole) return null;

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Confirm Role Change"
      description="Update workspace access privileges for this member."
      footer={
        <div className="flex items-center gap-2">
          <Button variant="soft" size="sm" onClick={onClose}>
            Cancel
          </Button>
          <Button
            variant="flare"
            size="sm"
            disabled={isLastAdminDemotion}
            onClick={onConfirm}
          >
            Confirm Change
          </Button>
        </div>
      }
    >
      <div className="space-y-4">
        {/* User Summary Card */}
        <div className="p-3.5 rounded-card bg-oat/50 border border-line flex items-center justify-between">
          <div>
            <p className="text-xs font-mono uppercase text-moss-soft">Target Account</p>
            <p className="font-semibold text-moss-ink text-sm truncate">{user.email}</p>
          </div>
          <div className="flex items-center gap-2">
            <Badge variant={getRoleBadgeVariant(user.role)}>
              {user.role}
            </Badge>
            <span className="text-moss-soft text-xs">➔</span>
            <Badge variant={getRoleBadgeVariant(targetRole)}>
              {targetRole}
            </Badge>
          </div>
        </div>

        {/* Safety Rule Invariant Check */}
        {isLastAdminDemotion ? (
          // WHY: Enforces prompt constraint: DO NOT let an admin demote themselves if they are the last admin
          <div
            role="alert"
            className="p-3.5 rounded-card bg-rose/30 border border-danger/30 text-danger text-sm font-sans space-y-1.5"
          >
            <p className="font-semibold flex items-center gap-1.5">
              <span>⚠️</span> Cannot Demote Last Administrator
            </p>
            <p className="text-xs text-danger/90 leading-relaxed">
              You are currently the only active administrator in this workspace. To prevent accidental
              workspace lockout, promote another team member to Administrator before changing your role.
            </p>
          </div>
        ) : (
          <div className="text-xs font-sans text-moss-soft space-y-2">
            <p>
              Changing this role will immediately update the user's data access permissions:
            </p>
            <ul className="list-disc pl-4 space-y-1 text-moss-ink">
              {targetRole === 'admin' && (
                <li>Grants unrestricted SQL access, data source management, and user administration.</li>
              )}
              {targetRole === 'analyst' && (
                <li>Grants access to retail transactions while masking customer PII (email, phone).</li>
              )}
              {targetRole === 'viewer' && (
                <li>Restricts access to branches, products, and order totals. Blocks customer and payment tables.</li>
              )}
            </ul>
          </div>
        )}
      </div>
    </Modal>
  );
}

export default RoleChangeModal;
