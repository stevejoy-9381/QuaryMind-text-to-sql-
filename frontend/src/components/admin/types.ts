import type { UserRole } from '../../lib/auth';

export interface AdminUser {
  id: number;
  email: string;
  role: UserRole;
  createdAt: string;
  lastActive: string;
}

export type PermissionLevel = 'Full' | 'Partial' | 'None';

export interface TablePermissionDetail {
  tableName: string;
  description: string;
  allColumns: string[];
  permissions: Record<
    UserRole,
    {
      level: PermissionLevel;
      allowedColumns: string[];
      restrictedColumns: string[];
      notes?: string;
    }
  >;
}

export interface RolePreviewSample {
  id: string;
  title: string;
  question: string;
  roleOutcomes: Record<
    UserRole,
    {
      allowed: boolean;
      statusText: string;
      sqlPreview?: string;
      refusalMessage?: string;
      serverRule: string;
    }
  >;
}
