import React, { useState } from 'react';
import type { UserRole } from '../../lib/auth';
import type { TablePermissionDetail, PermissionLevel } from './types';
import { ROLE_PERMISSIONS_MATRIX } from './constants';

export interface PermissionsMatrixProps {
  onPreviewRole?: (role: UserRole) => void;
}

/** Render appropriate badge for cell permission level. */
function getPermissionBadgeClass(level: PermissionLevel): string {
  if (level === 'Full') {
    return 'bg-mint text-mint-deep border-mint-deep/20';
  }
  if (level === 'Partial') {
    return 'bg-butter text-warning border-warning/30 hover:ring-2 hover:ring-warning/20 cursor-pointer';
  }
  return 'bg-rose text-danger border-danger/20';
}

/**
 * Role permissions matrix showing schema access by table across Admin, Analyst, and Viewer.
 * Cells display Full, Partial (with interactive column list popover), or None.
 */
export function PermissionsMatrix({ onPreviewRole }: PermissionsMatrixProps): React.ReactElement {
  const [activePopover, setActivePopover] = useState<{
    tableName: string;
    role: UserRole;
  } | null>(null);

  const togglePopover = (tableName: string, role: UserRole) => {
    if (activePopover?.tableName === tableName && activePopover?.role === role) {
      setActivePopover(null);
    } else {
      setActivePopover({ tableName, role });
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <h2 className="font-heading text-xl text-moss-ink">Role Permissions Matrix</h2>
          <p className="text-xs font-sans text-moss-soft">
            Granular table and column grants enforced at the PostgreSQL connection level.
          </p>
        </div>
        {onPreviewRole && (
          <div className="flex items-center gap-1.5">
            <span className="text-xs font-mono uppercase text-moss-soft mr-1">Preview Mode:</span>
            <button
              type="button"
              onClick={() => onPreviewRole('admin')}
              className="text-xs px-2.5 py-1 rounded-full bg-rose/40 text-danger font-medium hover:bg-rose transition-colors"
            >
              Admin
            </button>
            <button
              type="button"
              onClick={() => onPreviewRole('analyst')}
              className="text-xs px-2.5 py-1 rounded-full bg-lilac/50 text-lilac-deep font-medium hover:bg-lilac transition-colors"
            >
              Analyst
            </button>
            <button
              type="button"
              onClick={() => onPreviewRole('viewer')}
              className="text-xs px-2.5 py-1 rounded-full bg-oat text-moss-ink font-medium hover:bg-line transition-colors"
            >
              Viewer
            </button>
          </div>
        )}
      </div>

      <div className="w-full overflow-x-auto rounded-card border border-line bg-paper shadow-soft">
        <table className="w-full text-left text-sm font-sans border-collapse">
          <thead className="bg-oat border-b border-line text-xs uppercase font-medium text-moss-soft">
            <tr>
              <th className="px-4 py-3 min-w-[200px]">Table Name</th>
              <th className="px-4 py-3 text-center w-36">
                <div className="flex items-center justify-center gap-1">
                  <span>Admin</span>
                  <span className="w-2 h-2 rounded-full bg-rose inline-block" />
                </div>
              </th>
              <th className="px-4 py-3 text-center w-36">
                <div className="flex items-center justify-center gap-1">
                  <span>Analyst</span>
                  <span className="w-2 h-2 rounded-full bg-lilac inline-block" />
                </div>
              </th>
              <th className="px-4 py-3 text-center w-36">
                <div className="flex items-center justify-center gap-1">
                  <span>Viewer</span>
                  <span className="w-2 h-2 rounded-full bg-oat border border-line inline-block" />
                </div>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {ROLE_PERMISSIONS_MATRIX.map((tableItem: TablePermissionDetail) => {
              return (
                <tr key={tableItem.tableName} className="hover:bg-oat/40 transition-colors">
                  <td className="px-4 py-3">
                    <p className="font-mono font-semibold text-moss-ink text-sm">
                      {tableItem.tableName}
                    </p>
                    <p className="text-xs text-moss-soft leading-tight mt-0.5">
                      {tableItem.description} ({tableItem.allColumns.length} cols)
                    </p>
                  </td>

                  {/* Role Columns: admin, analyst, viewer */}
                  {(['admin', 'analyst', 'viewer'] as UserRole[]).map((role) => {
                    const perm = tableItem.permissions[role];
                    const isPopoverOpen =
                      activePopover?.tableName === tableItem.tableName &&
                      activePopover?.role === role;

                    return (
                      <td key={role} className="px-4 py-3 text-center relative">
                        <div className="inline-block relative">
                          <button
                            type="button"
                            onClick={() => {
                              if (perm.level === 'Partial') {
                                togglePopover(tableItem.tableName, role);
                              }
                            }}
                            className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-input text-xs font-sans font-semibold border transition-all ${getPermissionBadgeClass(
                              perm.level
                            )}`}
                            aria-expanded={isPopoverOpen}
                            aria-haspopup={perm.level === 'Partial' ? 'true' : undefined}
                          >
                            <span>{perm.level}</span>
                            {perm.level === 'Partial' && (
                              <span className="text-[10px] font-mono bg-warning/20 px-1 rounded">
                                info ▾
                              </span>
                            )}
                          </button>

                          {/* Column list popover for Partial permissions */}
                          {isPopoverOpen && perm.level === 'Partial' && (
                            <div
                              role="dialog"
                              aria-label={`${tableItem.tableName} ${role} column permissions`}
                              className="absolute left-1/2 -translate-x-1/2 top-full mt-2 w-72 bg-paper border border-line rounded-card shadow-warm p-4 z-40 text-left text-xs font-sans animate-fade-in"
                            >
                              <div className="flex items-center justify-between pb-2 border-b border-line mb-2">
                                <span className="font-mono font-semibold text-moss-ink">
                                  {tableItem.tableName} Columns
                                </span>
                                <button
                                  type="button"
                                  onClick={() => setActivePopover(null)}
                                  className="text-moss-soft hover:text-moss-ink font-bold px-1"
                                  aria-label="Close popover"
                                >
                                  ✕
                                </button>
                              </div>

                              <div className="space-y-2">
                                <div>
                                  <p className="text-[11px] font-mono uppercase text-mint-deep font-semibold mb-1">
                                    Allowed ({perm.allowedColumns.length}):
                                  </p>
                                  <div className="flex flex-wrap gap-1">
                                    {perm.allowedColumns.map((c) => (
                                      <span
                                        key={c}
                                        className="px-1.5 py-0.5 rounded bg-mint/30 text-mint-deep font-mono text-[10px]"
                                      >
                                        ✓ {c}
                                      </span>
                                    ))}
                                  </div>
                                </div>

                                <div>
                                  <p className="text-[11px] font-mono uppercase text-danger font-semibold mb-1">
                                    Restricted PII ({perm.restrictedColumns.length}):
                                  </p>
                                  <div className="flex flex-wrap gap-1">
                                    {perm.restrictedColumns.map((c) => (
                                      <span
                                        key={c}
                                        className="px-1.5 py-0.5 rounded bg-rose/40 text-danger font-mono text-[10px]"
                                      >
                                        🔒 {c}
                                      </span>
                                    ))}
                                  </div>
                                </div>

                                {perm.notes && (
                                  <p className="text-[11px] text-moss-soft pt-1 border-t border-line leading-relaxed">
                                    {perm.notes}
                                  </p>
                                )}
                              </div>
                            </div>
                          )}
                        </div>
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default PermissionsMatrix;
