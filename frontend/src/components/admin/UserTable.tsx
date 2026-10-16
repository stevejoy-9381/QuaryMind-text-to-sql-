import React, { useState } from 'react';
import type { UserRole } from '../../lib/auth';
import type { AdminUser } from './types';
import { Badge } from '../ui/Badge';
import { RoleChangeModal } from './RoleChangeModal';

export interface UserTableProps {
  users: AdminUser[];
  currentAdminEmail?: string;
  onRoleChanged: (userId: number, newRole: UserRole) => void;
}

/** Format ISO timestamp to readable date string. */
function formatDate(iso: string): string {
  try {
    const d = new Date(iso);
    return d.toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
    });
  } catch {
    return iso;
  }
}

/** Get badge variant for role string. */
function getRoleBadgeVariant(role: UserRole): 'danger' | 'info' | 'neutral' {
  if (role === 'admin') return 'danger';
  if (role === 'analyst') return 'info';
  return 'neutral';
}

/**
 * User administration table displaying account records with role switching Selects.
 */
export function UserTable({
  users,
  currentAdminEmail,
  onRoleChanged,
}: UserTableProps): React.ReactElement {
  const [selectedUser, setSelectedUser] = useState<AdminUser | null>(null);
  const [targetRole, setTargetRole] = useState<UserRole | null>(null);
  const [isModalOpen, setIsModalOpen] = useState<boolean>(false);

  // Calculate remaining admins count to detect last admin demotion
  const adminCount = users.filter((u) => u.role === 'admin').length;

  const handleSelectRole = (user: AdminUser, newRole: UserRole) => {
    if (user.role === newRole) return;
    setSelectedUser(user);
    setTargetRole(newRole);
    setIsModalOpen(true);
  };

  const isCurrentLastAdminDemotion = Boolean(
    selectedUser &&
      selectedUser.email === currentAdminEmail &&
      selectedUser.role === 'admin' &&
      targetRole !== 'admin' &&
      adminCount <= 1
  );

  const handleConfirmChange = () => {
    if (!selectedUser || !targetRole || isCurrentLastAdminDemotion) return;
    onRoleChanged(selectedUser.id, targetRole);
    setIsModalOpen(false);
    setSelectedUser(null);
    setTargetRole(null);
  };

  const handleCloseModal = () => {
    setIsModalOpen(false);
    setSelectedUser(null);
    setTargetRole(null);
  };

  return (
    <>
      <div className="w-full overflow-x-auto rounded-card border border-line bg-paper shadow-soft">
        <table className="w-full text-left text-sm font-sans border-collapse">
          <thead className="bg-oat border-b border-line text-xs uppercase font-medium text-moss-soft">
            <tr>
              <th className="px-4 py-3">User Email</th>
              <th className="px-4 py-3">Role Badge</th>
              <th className="px-4 py-3">Created</th>
              <th className="px-4 py-3">Last Active</th>
              <th className="px-4 py-3 text-right">Assign Role</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {users.map((u) => {
              const isSelf = u.email === currentAdminEmail;
              const isOnlyAdmin = isSelf && u.role === 'admin' && adminCount <= 1;

              return (
                <tr key={u.id} className="hover:bg-oat/50 transition-colors">
                  <td className="px-4 py-3 font-medium text-moss-ink">
                    <div className="flex items-center gap-2">
                      <span className="w-7 h-7 rounded-full bg-caramel/20 text-caramel flex items-center justify-center font-bold text-xs flex-shrink-0">
                        {u.email.charAt(0).toUpperCase()}
                      </span>
                      <div>
                        <p className="text-moss-ink font-medium leading-none">{u.email}</p>
                        {isSelf && (
                          <span className="text-[10px] text-moss-soft font-mono uppercase">
                            (Current Session)
                          </span>
                        )}
                      </div>
                    </div>
                  </td>

                  <td className="px-4 py-3">
                    <Badge variant={getRoleBadgeVariant(u.role)} dot>
                      {u.role}
                    </Badge>
                  </td>

                  <td className="px-4 py-3 text-moss-soft font-mono text-xs">
                    {formatDate(u.createdAt)}
                  </td>

                  <td className="px-4 py-3 text-moss-soft font-mono text-xs">
                    {u.lastActive}
                  </td>

                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex items-center gap-1.5">
                      <select
                        aria-label={`Change role for ${u.email}`}
                        value={u.role}
                        onChange={(e) => handleSelectRole(u, e.target.value as UserRole)}
                        className="text-xs font-sans font-medium px-2.5 py-1.5 rounded-input bg-paper border border-line text-moss-ink hover:bg-oat focus:outline-none focus:ring-1 focus:ring-rose cursor-pointer transition-colors"
                      >
                        <option value="admin">admin</option>
                        <option value="analyst">analyst</option>
                        <option value="viewer">viewer</option>
                      </select>
                      {isOnlyAdmin && (
                        <span
                          title="Last active admin cannot demote themselves"
                          className="text-xs text-danger cursor-help"
                          aria-label="Last admin locked"
                        >
                          🔒
                        </span>
                      )}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <RoleChangeModal
        isOpen={isModalOpen}
        user={selectedUser}
        targetRole={targetRole}
        isLastAdminDemotion={isCurrentLastAdminDemotion}
        onClose={handleCloseModal}
        onConfirm={handleConfirmChange}
      />
    </>
  );
}

export default UserTable;
